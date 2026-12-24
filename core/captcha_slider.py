# -*- coding: utf-8 -*-
"""超星拼图滑块：本地图像匹配、原生拖动及有界结果等待。"""
import io
import math
import re
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request

from PIL import Image, ImageFilter


READ_SLIDER_JS = r"""() => {
  const visible = e => {
    if (!e) return false;
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.display !== 'none' &&
      s.visibility !== 'hidden' && !!e.getClientRects().length;
  };
  const root = document.querySelector('#eject');
  if (!visible(root)) return null;
  // 旋转滑块复用同一组按钮和背景容器，交给专用流程处理。
  if (root.querySelector('img.cx_slide_rotate_piece')) return null;
  const knob = root.querySelector('.cx_rightBtn');
  const piece = root.querySelector('.cx_imgBtn img');
  const bg = root.querySelector('#cx_imgBg');
  // 有些题面只保留滑块提示和控件，没有可独立读取的拼图图片。
  if (!visible(knob) || !visible(bg)) {
    const hint = (root.innerText || '').replace(/\s+/g, '');
    return /拖动滑块(?:填充|完成)拼图/.test(hint) ? {ready: false} : null;
  }
  if (!piece) return {ready: false};
  const k = knob.getBoundingClientRect(), p = piece.getBoundingClientRect();
  const b = bg.getBoundingClientRect();
  const match = getComputedStyle(bg).backgroundImage.match(/url\(["']?(.*?)["']?\)/);
  return {background: match ? new URL(match[1], location.href).href : '',
    piece: piece.currentSrc || piece.src,
    ready: !!match && piece.complete && piece.naturalWidth > 0 && p.width > 1,
    width: b.width, height: b.height, pieceWidth: p.width,
    pieceLeft: p.left - b.left, naturalWidth: piece.naturalWidth,
    knob: {x:k.left,y:k.top,w:k.width,h:k.height}};
}"""


def read_slider(page):
    if page.__class__.__module__ == 'core.browser_win':
        return page.b.eval_js(f'({READ_SLIDER_JS})()', timeout=2)
    return page.evaluate(READ_SLIDER_JS)


def is_slider(page):
    # 以实际可见的控件为准；旧缓存脚本可能无视 window.captchaType。
    try:
        return bool(read_slider(page))
    except (AttributeError, RuntimeError, TypeError):
        return False


def is_icon(page):
    try:
        return page.evaluate(r"""() => {
          const e = document.querySelector('#eject .cx_click-tip');
          return !!e && e.getBoundingClientRect().width > 1 &&
            getComputedStyle(e).display !== 'none';
        }""") is True
    except (AttributeError, RuntimeError, TypeError):
        return False


def same_challenge(before, after):
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    return (before.get('background') == after.get('background') and
            before.get('piece') == after.get('piece') and
            all(abs(before.get(k, 0) - after.get(k, 0)) < 0.5
                for k in ('width', 'height', 'pieceWidth')))


def solve_offset(background_bytes, piece_bytes):
    """返回原图横向位移及置信分数；不确定时拒绝，不把装饰缺口当目标。"""
    with Image.open(io.BytesIO(background_bytes)) as raw_bg, \
            Image.open(io.BytesIO(piece_bytes)) as raw_piece:
        bw, bh = raw_bg.size
        pw, ph = raw_piece.size
        if not (64 <= bw <= 1024 and 32 <= bh <= 512 and
                12 <= pw <= 128 and pw < bw and ph == bh):
            raise ValueError('滑块图像尺寸不受支持')
        bg = raw_bg.convert('L')
        piece_rgb = raw_piece.convert('RGB')
        piece = piece_rgb.convert('L')
    # 小图为黑底 JPEG，不是透明 PNG；去掉黑底、JPEG 边缘和黄色描边。
    mask = Image.new('L', (pw, ph))
    rgb = piece_rgb.load()
    mask.putdata([255 if max(rgb[x, y]) > 45 else 0
                  for y in range(ph) for x in range(pw)])
    mask = mask.filter(ImageFilter.MinFilter(7))
    points = [(x, y) for y in range(3, ph - 3, 2)
              for x in range(3, pw - 3, 2) if mask.getpixel((x, y))]
    if len(points) < 50:
        raise ValueError('拼图有效区域不足')
    samples = [piece.getpixel(point) for point in points]
    mean = sum(samples) / len(samples)
    centered = [value - mean for value in samples]
    energy = sum(value * value for value in centered)
    if energy / len(points) < 25:
        raise ValueError('拼图纹理不足，不能可靠定位')
    pixels = bg.load()
    scores = []
    for offset in range(1, bw - pw):
        values = [pixels[x + offset, y] for x, y in points]
        total = sum(values)
        variance = sum(v * v for v in values) - total * total / len(values)
        score = (sum(a * b for a, b in zip(centered, values)) /
                 math.sqrt(energy * variance)) if variance > 1 else -1
        scores.append((score, offset))
    scores.sort(reverse=True)
    best, offset = scores[0]
    alternate = max((score for score, x in scores if abs(x - offset) > 8),
                    default=-1)
    if best < 0.75 or best - alternate < 0.06:
        raise ValueError('拼图匹配置信度不足或存在多个相似位置')
    return {'offset': offset, 'width': bw, 'score': best,
            'margin': best - alternate}


def _error_detail(exc):
    """保留网络错误原因，但挑战 URL 和查询参数不进入日志。"""
    reason = getattr(exc, 'reason', None)
    text = str(exc)
    if reason is not None and str(reason) not in text:
        text = f'{text}; reason={reason}'
    text = re.sub(r"https?://[^\s<>\"']+", '<URL已省略>', text)
    return text[:300] or '无异常详情'


def _check_image_data(data):
    if not data:
        raise ValueError('滑块图像为空')
    if len(data) > 1024 * 1024:
        raise ValueError('滑块图像超过大小限制')
    return data


def download_image(url, log, timeout=10, page=None):
    parsed = urllib.parse.urlsplit(url)
    rotate_path = re.fullmatch(
        r'/slide_rotate_v2_\d+/(?:border|template)/[A-Za-z0-9]+\.(?:jpg|png)',
        parsed.path)
    if (parsed.scheme != 'https' or parsed.username or parsed.password or
            parsed.hostname not in ('captcha-b.cxdmp.com', 'captcha-b.chaoxing.com') or
            not (rotate_path or parsed.path.startswith(('/slide/big/', '/slide/small/')))):
        raise ValueError('滑块图像来源不受支持')
    started = time.monotonic()
    deadline = started + timeout
    label = '拼图' if ('/small/' in parsed.path or '/template/' in parsed.path) else '背景'
    log(f'[slider] 开始下载{label}，来源={parsed.hostname}，总期限={timeout}s')

    reader = getattr(page, 'read_image_bytes', None) if page is not None else None
    if callable(reader):
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('浏览器资源读取期限已耗尽')
            log(f'[slider] 开始读取 WebView2 已加载{label}，'
                f'超时={min(2, remaining):.2f}s')
            data = _check_image_data(reader(url, timeout=min(2, remaining)))
            log(f'[slider] {label}读取完成，来源=WebView2，'
                f'耗时={time.monotonic() - started:.2f}s')
            return data
        except Exception as exc:
            log(f'[slider] {label}浏览器资源读取失败: {type(exc).__name__} '
                f'({_error_detail(exc)})，回退 Python 下载')

    request = urllib.request.Request(url, headers={
        'Referer': 'https://remote.chaoxing.com/',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
    })
    last_error = None
    for direct in (False, True):
        source = 'Python直连' if direct else 'Python'
        try:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('滑块图像下载期限已耗尽')
            if direct:
                # 系统代理失效时，沿用点选验证码的真实路由直连兜底。
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler({}))
                response_context = opener.open(request, timeout=remaining)
            else:
                response_context = urllib.request.urlopen(
                    request, timeout=remaining)
            with response_context as response:
                data = _check_image_data(response.read(1024 * 1024 + 1))
            log(f'[slider] {label}下载完成，来源={source}，'
                f'耗时={time.monotonic() - started:.2f}s')
            return data
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            action = '，下载失败' if direct else '，尝试直连'
            log(f'[slider] {label}{source}请求失败: {type(exc).__name__} '
                f'({_error_detail(exc)})，耗时={time.monotonic() - started:.2f}s'
                f'{action}')
        except Exception as exc:
            log(f'[slider] {label}{source}响应无效: {type(exc).__name__} '
                f'({_error_detail(exc)})')
            raise RuntimeError(
                f'{label}下载失败 ({type(exc).__name__}: {_error_detail(exc)})'
            ) from None
    raise RuntimeError(
        f'{label}下载失败 ({type(last_error).__name__}: '
        f'{_error_detail(last_error)})') from None


def _pause(seconds, cancel):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if cancel and cancel():
            raise InterruptedError('滑块验证已取消')
        time.sleep(min(0.1, max(0, deadline - time.monotonic())))


def wait_result(page, sms_sent, popup_visible, timeout, cancel):
    """短信发送、本轮短信或登录状态确认后才继续，关闭/过期不等于通过。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if cancel and cancel():
            return 'cancelled'
        if sms_sent(page):
            return 'pass'
        visible = popup_visible(page)
        if visible and (is_icon(page) or not is_slider(page)):
            return 'icon'
        if not visible:
            # SDK 先收起验证框，成功回调/短信请求可能稍晚完成。
            for _ in range(15):
                if cancel and cancel():
                    return 'cancelled'
                if sms_sent(page):
                    return 'pass'
                _pause(0.1, cancel)
            return 'closed'
        _pause(0.2, cancel)
    return 'open'


def handle_slider(page, cfg, log, *, sms_sent, popup_visible,
                  refresh, cancel=None, manual_timeout=300, on_kind=None):
    """True/False 为终态；站点换成点选题时返回 None，交还既有点选流程。"""
    started = time.monotonic()
    attempts = max(1, min(10, int(cfg.get('captcha_max_attempts', 10))))
    log(f'[slider] 自动验证任务已领取，开始执行，上限={attempts}次，超时=90s')
    try:
        for attempt in range(1, attempts + 1):
            if cancel and cancel():
                raise InterruptedError('滑块验证已取消')
            if time.monotonic() - started >= 90:
                log('[slider] 自动验证超时，停止重试')
                break
            if not popup_visible(page):
                return bool(sms_sent(page))
            if is_icon(page) or not is_slider(page):
                log('[slider] 当前弹窗已无滑块，重新判断题型')
                return None
            try:
                if cancel and cancel():
                    raise InterruptedError('滑块验证已取消')
                snapshot = read_slider(page)
                ready_deadline = min(started + 90, time.monotonic() + 5)
                while ((not snapshot or not snapshot.get('ready')) and
                       time.monotonic() < ready_deadline):
                    if sms_sent(page):
                        log('[slider] 等待拼图期间已确认短信或登录状态')
                        return True
                    _pause(0.2, cancel)
                    snapshot = read_slider(page)
                if not snapshot:
                    log('[slider] 等待拼图期间滑块已消失，复核弹窗状态')
                    return None if popup_visible(page) else bool(sms_sent(page))
                if not snapshot.get('ready'):
                    # 反复刷新会打断用户正在进行的验证，保留当前题面。
                    log(f'[slider] 未读到可用拼图，停止刷新，耗时={time.monotonic() - started:.1f}s')
                    break
                background = download_image(snapshot['background'], log, page=page)
                if cancel and cancel():
                    raise InterruptedError('滑块验证已取消')
                piece = download_image(snapshot['piece'], log, page=page)
                if cancel and cancel():
                    raise InterruptedError('滑块验证已取消')
                solution = solve_offset(background, piece)
                if time.monotonic() - started >= 90:
                    log('[slider] 图像处理已达到自动验证期限，不再提交拖动')
                    break
                if not same_challenge(snapshot, read_slider(page)):
                    raise ValueError('图像识别期间验证码已刷新或窗口已缩放')
                offset = solution['offset'] * snapshot['width'] / solution['width']
                log(f'[slider] 第{attempt}次本地匹配通过，已提交拖动任务')
                if not page.drag_slider(snapshot, offset, cancel=cancel):
                    raise RuntimeError('拖动未执行')
                result = wait_result(page, sms_sent, popup_visible, 9, cancel)
                if result == 'pass':
                    log(f'[slider] 站点校验通过，耗时={time.monotonic() - started:.2f}s')
                    return True
                if result == 'cancelled':
                    raise InterruptedError('滑块验证已取消')
                if result == 'icon':
                    log('[slider] 滑块题型已变化，重新判断题型')
                    return None
                if result == 'closed':
                    log('[slider] 验证框已关闭但未确认通过，结束本轮')
                    return False
                log(f'[slider] 第{attempt}次站点未确认通过')
            except InterruptedError:
                raise
            except Exception as exc:
                log(f'[slider] 第{attempt}次失败: {type(exc).__name__}: {exc}\n'
                    f'{traceback.format_exc(limit=4)}')
            if attempt < attempts:
                if cancel and cancel():
                    raise InterruptedError('滑块验证已取消')
                if not is_slider(page):
                    return None
                refresh(page, log)
        if cancel and cancel():
            raise InterruptedError('滑块验证已取消')
        if sms_sent(page):
            log('[slider] 转人工前已确认短信或登录状态')
            return True
        if not popup_visible(page):
            log('[slider] 转人工前弹窗已关闭，等待登录流程复核')
            return False
        if on_kind:
            on_kind('slider_manual')
        log(f'[slider] 等待用户在内置浏览器拖动滑块，上限={manual_timeout}秒')
        page.bring_to_front()
        result = wait_result(page, sms_sent, popup_visible, manual_timeout, cancel)
        reason = '等待超时' if result == 'open' else result
        log(f'[slider] 人工等待结束，结果={reason}，总耗时={time.monotonic() - started:.1f}s')
        if result == 'icon':
            return None
        return result == 'pass'
    except InterruptedError:
        log('[slider] 验证已取消')
        return False
