"""textclick_v2 汉字点选，复用已有模型配置与网页点击入口。"""
import io
import json
import math
import re
import time
import unicodedata
from urllib.parse import urlsplit

from PIL import Image


READ_TEXT_JS = r"""() => {
    const root = document.querySelector('#eject');
    const bg = root?.querySelector('#cx_imgBg');
    if (!bg || !root.getClientRects().length ||
        getComputedStyle(root).display === 'none' ||
        getComputedStyle(root).visibility === 'hidden') return null;
    const rect = bg.getBoundingClientRect(), style = getComputedStyle(bg);
    if (rect.width <= 1 || rect.height <= 1) return null;
    const tip = root.querySelector('.cx_click-tip');
    const line = (tip?.innerText || root.innerText || '').match(/请依次点击[^\n]*/u);
    const match = style.backgroundImage.match(/url\(["']?(.*?)["']?\)/);
    if (!line || !match) return null;
    return {url:new URL(match[1], location.href).href, tip:line[0],
        width:rect.width, height:rect.height, size:style.backgroundSize,
        position:style.backgroundPosition};
}"""


def read_text(page):
    value = page.evaluate(READ_TEXT_JS)
    if not isinstance(value, dict):
        return None
    tip = str(value.get('tip') or '')
    words = re.findall(r'["“「‘\x27]([^"”」’\x27]+)["”」’\x27]', tip)
    words = [word.strip() for word in words]
    if not 1 <= len(words) <= 6 or any(not word or len(word) > 4 for word in words):
        return None
    url = urlsplit(str(value.get('url') or ''))
    if (url.scheme != 'https' or url.hostname not in
            ('captcha-b.cxdmp.com', 'captcha-c.cxdmp.com', 'captcha.cxdmp.com')
            or url.port not in (None, 443) or not url.path.startswith('/text')):
        return None
    if any(type(value.get(k)) not in (int, float) or not math.isfinite(value[k])
           or value[k] <= 1 for k in ('width', 'height')):
        return None
    value['words'] = words
    return value


def model_points(answer, words):
    """模型必须回显目标顺序，并使用相对于整幅题图的 0～1000 坐标。"""
    if not isinstance(answer, str) or len(answer) > 12000:
        raise ValueError('模型结果格式无效')
    raw = re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$', '', answer).strip()
    data = json.loads(raw)
    points = data.get('points') if isinstance(data, dict) else None
    if not isinstance(points, list) or len(points) != len(words):
        raise ValueError('模型返回的文字数量不符')
    coordinates = []
    for item, word in zip(points, words):
        if not isinstance(item, dict):
            raise ValueError('模型坐标格式无效')
        actual = unicodedata.normalize('NFC', str(item.get('text')))
        if actual != unicodedata.normalize('NFC', word):
            raise ValueError('模型返回的文字顺序不符')
        x, y = item.get('x'), item.get('y')
        if any(type(v) not in (int, float) or not math.isfinite(v) or not 0 < v < 1000
               for v in (x, y)):
            raise ValueError('模型坐标无效或越界')
        if any(math.hypot(x - old_x, y - old_y) < 15 for old_x, old_y in coordinates):
            raise ValueError('模型返回重复点击位置')
        coordinates.append((x, y))
    return coordinates


def image_for_model(raw, snapshot):
    """只接受完整题图，防止背景裁切或缩放造成坐标错位。"""
    with Image.open(io.BytesIO(raw)) as img:
        width, height = img.size
        if not (40 <= width <= 4096 and 40 <= height <= 4096):
            raise ValueError('题图尺寸异常')
        rw, rh = float(snapshot['width']), float(snapshot['height'])
        if rw <= 0 or rh <= 0 or abs(width / height - rw / rh) > 0.03:
            raise ValueError('题图与网页比例不同')
        size = snapshot['size']
        natural_size = abs(width-rw) < 1 and abs(height-rh) < 1
        pixels = re.fullmatch(r'([\d.]+)px(?: ([\d.]+)px| auto)?', size)
        explicit_size = pixels and abs(float(pixels[1]) - rw) < 1 and (
            pixels[2] is None or abs(float(pixels[2]) - rh) < 1)
        if not explicit_size and size not in ('cover', 'contain', '100% 100%', '100%', '100% auto'):
            if size not in ('auto', 'auto auto') or not natural_size:
                raise ValueError('网页题图缩放方式无法确认')
        out = io.BytesIO()
        img.convert('RGB').save(out, format='JPEG', quality=95)
        return out.getvalue()


def handle_text(page, cfg, log, *, cancel, passed, visible, call_model,
                download, click, refresh):
    """True/False 是验证终态，None 交回原网页人工处理。"""
    start = time.monotonic()
    deadline = start + 90
    attempts = max(1, min(10, int(cfg.get('captcha_max_attempts', 10))))
    log(f'[textclick] 自动点字任务已领取，开始执行，上限 {attempts} 次，预算 90 秒')
    try:
        for attempt in range(1, attempts + 1):
            if cancel and cancel():
                log('[textclick] 自动点字已取消')
                return False
            if passed():
                return True
            if time.monotonic() >= deadline:
                break
            snapshot = read_text(page)
            ready_deadline = min(deadline, time.monotonic() + 5)
            while not snapshot and visible(page) and time.monotonic() < ready_deadline:
                if cancel and cancel():
                    return False
                if passed():
                    return True
                time.sleep(0.2)
                snapshot = read_text(page)
            if not snapshot:
                log('[textclick] 当前题目或文字指令不可用，转原页人工处理')
                return None
            log(f'[textclick] 第 {attempt} 次读取当前题图，浏览器超时 5 秒，CDN 每次 10 秒')
            raw = None
            reader = getattr(page, 'read_image_bytes', None)
            if callable(reader):
                try:
                    raw = reader(snapshot['url'], timeout=5)
                except Exception as exc:
                    log(f'[textclick] 浏览器取图失败，类型={type(exc).__name__}，尝试 CDN')
            if not isinstance(raw, bytes) or not raw:
                raw = download(snapshot['url'], timeout=10)
            picture = image_for_model(raw, snapshot)
            log(f'[textclick] 第 {attempt} 次题图已就绪')
            if (cancel and cancel()) or time.monotonic() >= deadline:
                break
            prompt = (
                'Locate the following Chinese characters in the provided CAPTCHA image, '
                'in exactly this order: ' + json.dumps(snapshot['words'], ensure_ascii=False) +
                '. Click the center of each large overlaid target character. Ignore decorative '
                'background text. Coordinates MUST be normalized to 0..1000 relative to the '
                'ENTIRE image, not pixel coordinates. Return ONLY JSON '
                '{"points":[{"text":"target character","x":500,"y":500},...]}. '
                'If any character is ambiguous, return {"points":[]}.')
            log(f'[textclick] 第 {attempt} 次提交视觉识别，超时最多 35 秒')
            answer = call_model(picture, cfg['vlm'], prompt=prompt, log=None,
                                timeout=min(35, max(1, deadline-time.monotonic())))
            try:
                points = model_points(answer, snapshot['words'])
            except (ValueError, TypeError) as exc:
                log(f'[textclick] 第 {attempt} 次识别未通过校验，类型={type(exc).__name__}')
                points = []
            if cancel and cancel():
                log('[textclick] 识别结束后已取消，停止点击')
                return False
            if passed():
                return True
            if time.monotonic() >= deadline:
                break
            current = read_text(page)
            if current != snapshot:
                log('[textclick] 题目或布局已变化，丢弃旧坐标')
                continue
            if points:
                log(f'[textclick] 第 {attempt} 次识别完成，开始按顺序点击 {len(points)} 个文字')
                for index, (x, y) in enumerate(points, 1):
                    if cancel and cancel():
                        return False
                    if passed():
                        return True
                    if time.monotonic() >= deadline or read_text(page) != snapshot:
                        log('[textclick] 点击期间题目变化或超时，停止提交剩余坐标')
                        return None
                    click(page, x * snapshot['width'] / 1000,
                          y * snapshot['height'] / 1000, index)
                result_deadline = min(deadline, time.monotonic() + 10)
                while time.monotonic() < result_deadline:
                    if cancel and cancel():
                        return False
                    if passed():
                        log('[textclick] 站点已确认验证通过')
                        return True
                    time.sleep(0.2)
                if not visible(page):
                    log('[textclick] 弹窗已关闭，移交登录入口核对短信')
                    return False
            if attempt < attempts and time.monotonic() < deadline and read_text(page) == snapshot:
                if cancel and cancel():
                    return False
                log('[textclick] 当前题未确认通过，刷新后重试')
                refresh(page, log)
    except Exception as exc:
        # 外部异常可能包含地址和凭据，仅记录类型与阶段。
        log(f'[textclick] 自动点字失败，类型={type(exc).__name__}，转原页人工处理')
    finally:
        log(f'[textclick] 自动点字任务结束，耗时 {time.monotonic()-start:.1f} 秒')
    return None
