# -*- coding: utf-8 -*-
"""超星旋转滑块（slide_rotate_v2）：本地形状匹配、原生拖动及有界结果等待。

题面由一张带暗色剪影的背景图和一条可平移并旋转的物体长条组成。
拖动滑块时长条按 k*位移 旋转（k 由服务端下发），需要让长条中的某个
物体正好覆盖背景里对应的剪影；其它物体和多余剪影都是干扰。
"""
import io
import math
import re
import time
import traceback

from PIL import Image, ImageFilter

from .captcha_slider import _pause, download_image, is_icon

SCENE_WIDTH = 320
PIECE_WIDTH = 60
MAX_TRAVEL = SCENE_WIDTH - PIECE_WIDTH
SCALE_RATIO = (SCENE_WIDTH / 2 - PIECE_WIDTH) / SCENE_WIDTH
MAX_KN = MAX_TRAVEL * SCALE_RATIO
MIN_SCORE = 0.35
MIN_MARGIN = 0.08
DARK_LEVEL = 96

READ_ROTATE_JS = r"""() => {
  const visible = e => {
    if (!e) return false;
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 1 && r.height > 1 && s.display !== 'none' &&
      s.visibility !== 'hidden' && !!e.getClientRects().length;
  };
  const root = document.querySelector('#eject');
  if (!visible(root)) return null;
  const knob = root.querySelector('.cx_rightBtn');
  const bg = root.querySelector('#cx_imgBg');
  const piece = root.querySelector('img.cx_slide_rotate_piece');
  if (!visible(knob) || !visible(bg) || !piece) return null;
  const k = knob.getBoundingClientRect(), b = bg.getBoundingClientRect();
  const tip = root.querySelector('.cx_slider_tip');
  const match = getComputedStyle(bg).backgroundImage.match(/url\(["']?(.*?)["']?\)/);
  return {background: match ? new URL(match[1], location.href).href : '',
    piece: piece.currentSrc || piece.src,
    ready: !!match && !!piece.src && piece.complete && piece.naturalWidth > 0,
    width: b.width, height: b.height,
    naturalWidth: piece.naturalWidth, naturalHeight: piece.naturalHeight,
    origin: getComputedStyle(piece).transformOrigin,
    transform: piece.style.transform || '',
    travel: tip ? Math.max(1, Math.round(tip.getBoundingClientRect().width) - 40) : 0,
    knobLeft: k.left - b.left,
    knob: {x: k.left, y: k.top, w: k.width, h: k.height}};
}"""


def read_rotate(page):
    if page.__class__.__module__ == 'core.browser_win':
        return page.b.eval_js(f'({READ_ROTATE_JS})()', timeout=2)
    return page.evaluate(READ_ROTATE_JS)


def is_rotate(page):
    try:
        return bool(read_rotate(page))
    except (AttributeError, RuntimeError, TypeError):
        return False


def same_challenge(before, after):
    if not isinstance(before, dict) or not isinstance(after, dict):
        return False
    return (before.get('background') == after.get('background') and
            before.get('piece') == after.get('piece') and
            abs(before.get('width', 0) - after.get('width', 0)) < 0.5)


def pivot_bottom(snapshot):
    origin = str(snapshot.get('origin') or '').split()
    try:
        return float(origin[1].rstrip('px')) > snapshot['height'] / 2
    except (IndexError, ValueError):
        return True


def parse_transform(text):
    """解析 SDK 写入的 translateX(Apx) rotate(Bdeg)，返回 (A, B)。"""
    match = re.fullmatch(
        r'\s*translateX\((-?[\d.]+)px\)\s*rotate\((-?[\d.]+)deg\)\s*', text or '')
    if not match:
        raise ValueError('未读到长条变换')
    return float(match.group(1)), float(match.group(2))


def _components(alpha, width, height):
    seen = [[False] * width for _ in range(height)]
    result = []
    for y in range(height):
        for x in range(width):
            if alpha.getpixel((x, y)) <= 128 or seen[y][x]:
                continue
            stack = [(x, y)]
            seen[y][x] = True
            points = []
            while stack:
                cx, cy = stack.pop()
                points.append((cx, cy))
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if (0 <= nx < width and 0 <= ny < height and
                            not seen[ny][nx] and alpha.getpixel((nx, ny)) > 128):
                        seen[ny][nx] = True
                        stack.append((nx, ny))
            if len(points) >= 40:
                result.append(points)
    return result


class RotateSolver:
    """长条各物体向内收缩后的形状，与背景暗色剪影的重合度匹配。"""

    def __init__(self, background_bytes, piece_bytes, bottom_pivot):
        with Image.open(io.BytesIO(background_bytes)) as raw_bg, \
                Image.open(io.BytesIO(piece_bytes)) as raw_piece:
            bg = raw_bg.convert('RGB')
            piece = raw_piece.convert('RGBA')
        self.width, height = bg.size
        piece_width, piece_height = piece.size
        if not (200 <= self.width <= 640 and 80 <= height <= 320 and
                12 <= piece_width < self.width and piece_height <= height):
            raise ValueError('旋转滑块图像尺寸不受支持')
        self.scale = self.width / SCENE_WIDTH
        self.pivot_y = piece_height if bottom_pivot else 0
        self.pivot_x = piece_width
        grey = bg.convert('L')
        self.dark = [[1 if grey.getpixel((x, y)) < DARK_LEVEL else 0
                      for x in range(self.width)] for y in range(height)]
        alpha = piece.split()[3]
        eroded = alpha.filter(ImageFilter.MinFilter(5))
        self.objects = []
        for points in _components(alpha, piece_width, piece_height):
            core = [p for p in points if eroded.getpixel(p) > 128]
            self.objects.append((points, core if len(core) >= 20 else points))

    def _shape(self, points, kn, deg):
        rad = math.radians(deg)
        cos, sin = math.cos(rad), math.sin(rad)
        shape = set()
        for x, y in points:
            dx, dy = x - self.pivot_x, y - self.pivot_y
            sx = int(self.pivot_x + kn + dx * cos - dy * sin)
            sy = int(self.pivot_y + dx * sin + dy * cos)
            if 0 <= sx < self.width and 0 <= sy < len(self.dark):
                shape.add((sx, sy))
        return shape

    def _score(self, core, kn, deg):
        shape = self._shape(core, kn, deg)
        if not shape:
            return 0.0
        xs = [p[0] for p in shape]
        ys = [p[1] for p in shape]
        dark_near = 0
        for y in range(max(0, min(ys) - 1), min(len(self.dark), max(ys) + 2)):
            row = self.dark[y]
            for x in range(max(0, min(xs) - 1), min(self.width, max(xs) + 2)):
                if row[x] and (x, y) not in shape:
                    dark_near += 1
        union = len(shape) + dark_near
        inter = sum(1 for x, y in shape if self.dark[y][x])
        return inter / union if union else 0.0

    def _curve(self, core, k, step):
        limit = MAX_KN * self.scale
        kn = 0.0
        curve = []
        while kn <= limit + 1e-6:
            curve.append((self._score(core, kn, k * kn), kn))
            kn += step
        return curve

    def solve(self, k):
        """返回场景单位的位移；k 为拖动中途读取的旋转系数。"""
        k = float(k)
        if not math.isfinite(k) or not 0.5 <= abs(k) <= 1.6:
            raise ValueError(f'旋转系数异常 ({k:.3f})')
        if (k > 0) != (self.pivot_y > 0):
            raise ValueError('旋转系数与旋转中心不一致')
        limit = MAX_KN * self.scale
        best = None
        rival = 0.0
        for index, (points, core) in enumerate(self.objects):
            curve = self._curve(core, k, max(0.5, self.scale))
            peak = max(curve)
            fine = peak
            for delta in range(-4, 5):
                kn = min(max(peak[1] + delta * 0.25 * self.scale, 0.0), limit)
                value = self._score(core, kn, k * kn)
                if value > fine[0]:
                    fine = (value, kn)
            far = max((s for s, x in curve if abs(x - peak[1]) > 6 * self.scale),
                      default=0.0)
            entry = (fine[0], fine[1] / self.scale, index, len(points))
            if best is not None and entry[0] <= best[0]:
                rival = max(rival, entry[0], far)
                continue
            rival = max(rival, far, best[0]) if best else max(rival, far)
            best = entry
        margin = best[0] - rival
        if best[0] < MIN_SCORE or margin < MIN_MARGIN:
            raise ValueError(
                f'剪影匹配不可靠 (重合度={best[0]:.2f}, 差距={margin:.2f})')
        return {'kn': best[1], 'score': best[0], 'margin': margin,
                'object': best[2], 'area': best[3], 'k': k,
                'angle': k * best[1]}


def wait_result(page, sms_sent, popup_visible, timeout, cancel):
    """短信发送、本轮短信或登录状态确认后才继续，关闭/过期不等于通过。"""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if cancel and cancel():
            return 'cancelled'
        if sms_sent(page):
            return 'pass'
        visible = popup_visible(page)
        if visible and (is_icon(page) or not is_rotate(page)):
            return 'icon'
        if not visible:
            for _ in range(15):
                if cancel and cancel():
                    return 'cancelled'
                if sms_sent(page):
                    return 'pass'
                _pause(0.1, cancel)
            return 'closed'
        _pause(0.2, cancel)
    return 'open'


def handle_rotate(page, cfg, log, *, sms_sent, popup_visible,
                  refresh, cancel=None, manual_timeout=300, on_kind=None):
    """True/False 为终态；站点换成点选题时返回 None，交还既有点选流程。"""
    started = time.monotonic()
    attempts = max(1, min(10, int(cfg.get('captcha_max_attempts', 10))))
    log(f'[rotate] 自动验证任务已领取，开始执行，上限={attempts}次，超时=90s')
    try:
        for attempt in range(1, attempts + 1):
            if cancel and cancel():
                raise InterruptedError('旋转滑块验证已取消')
            if time.monotonic() - started >= 90:
                log('[rotate] 自动验证超时，停止重试')
                break
            if not popup_visible(page):
                return bool(sms_sent(page))
            if is_icon(page) or not is_rotate(page):
                log('[rotate] 当前弹窗已无旋转滑块，重新判断题型')
                return None
            try:
                if cancel and cancel():
                    raise InterruptedError('旋转滑块验证已取消')
                snapshot = read_rotate(page)
                ready_deadline = min(started + 90, time.monotonic() + 5)
                while ((not snapshot or not snapshot.get('ready')) and
                       time.monotonic() < ready_deadline):
                    if sms_sent(page):
                        log('[rotate] 等待图像期间已确认短信或登录状态')
                        return True
                    _pause(0.2, cancel)
                    snapshot = read_rotate(page)
                if not snapshot:
                    log('[rotate] 等待图像期间旋转滑块已消失，复核弹窗状态')
                    return None if popup_visible(page) else bool(sms_sent(page))
                if not snapshot.get('ready') or snapshot.get('travel', 0) < 100:
                    log(f'[rotate] 未读到可用图像或滑块行程，停止刷新，'
                        f'耗时={time.monotonic() - started:.1f}s')
                    break
                background = download_image(snapshot['background'], log, page=page)
                if cancel and cancel():
                    raise InterruptedError('旋转滑块验证已取消')
                piece = download_image(snapshot['piece'], log, page=page)
                if cancel and cancel():
                    raise InterruptedError('旋转滑块验证已取消')
                solver = RotateSolver(background, piece, pivot_bottom(snapshot))
                if time.monotonic() - started >= 90:
                    log('[rotate] 图像处理已达到自动验证期限，不再提交拖动')
                    break
                log(f'[rotate] 第{attempt}次图像已就绪，物体数={len(solver.objects)}，'
                    f'提交拖动任务')
                if not page.drag_rotate(snapshot, solver, cancel=cancel):
                    raise RuntimeError('拖动未执行')
                result = wait_result(page, sms_sent, popup_visible, 9, cancel)
                if result == 'pass':
                    log(f'[rotate] 站点校验通过，耗时={time.monotonic() - started:.2f}s')
                    return True
                if result == 'cancelled':
                    raise InterruptedError('旋转滑块验证已取消')
                if result == 'icon':
                    log('[rotate] 题型已变化，重新判断题型')
                    return None
                if result == 'closed':
                    log('[rotate] 验证框已关闭但未确认通过，结束本轮')
                    return False
                log(f'[rotate] 第{attempt}次站点未确认通过')
            except InterruptedError:
                raise
            except Exception as exc:
                log(f'[rotate] 第{attempt}次失败: {type(exc).__name__}: {exc}\n'
                    f'{traceback.format_exc(limit=4)}')
            if attempt < attempts:
                if cancel and cancel():
                    raise InterruptedError('旋转滑块验证已取消')
                if not is_rotate(page):
                    return None
                refresh(page, log)
        if cancel and cancel():
            raise InterruptedError('旋转滑块验证已取消')
        if sms_sent(page):
            log('[rotate] 转人工前已确认短信或登录状态')
            return True
        if not popup_visible(page):
            log('[rotate] 转人工前弹窗已关闭，等待登录流程复核')
            return False
        if on_kind:
            on_kind('rotate_manual')
        log(f'[rotate] 等待用户在内置浏览器拖动旋转滑块，上限={manual_timeout}秒')
        page.bring_to_front()
        result = wait_result(page, sms_sent, popup_visible, manual_timeout, cancel)
        reason = '等待超时' if result == 'open' else result
        log(f'[rotate] 人工等待结束，结果={reason}，总耗时={time.monotonic() - started:.1f}s')
        if result == 'icon':
            return None
        return result == 'pass'
    except InterruptedError:
        log('[rotate] 验证已取消')
        return False
