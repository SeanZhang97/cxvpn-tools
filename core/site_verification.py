"""站点题型判断，以及自动验证失败后的原页人工等待。"""
import time


def click_kind(page):
    kind = page.evaluate(r"""() => {
        const root = document.querySelector('#eject');
        if (!root) return 'unknown';
        const tip = root.querySelector('.cx_click-tip');
        const declared = window.captchaType;
        if (declared && !['textclick_v2', 'iconclick', 'slider_v2'].includes(declared))
            return 'unknown';
        if (declared === 'textclick_v2' ||
            /请依次点击\s*["“「'‘]/u.test(root.innerText || ''))
            return 'textclick_v2';
        const icons = root.querySelectorAll(
            '.cx_click-tip img, .cx_tips__answer img, .cx_tips__answer_div img');
        if ([...icons].some(img => img.getBoundingClientRect().width > 0 &&
                getComputedStyle(img).visibility === 'visible') &&
            (!tip || tip.getBoundingClientRect().width > 0)) return 'iconclick';
        return 'unknown';
    }""")
    return kind if kind in ('textclick_v2', 'iconclick') else 'unknown'


def wait_on_site(page, kind, log, timeout, cancel, passed, visible):
    label = {'textclick_v2': '汉字点选', 'iconclick': '图标点选'}.get(kind, '未适配题型')
    start = time.monotonic()
    deadline = start + timeout
    log(f'[captcha] {label}已转交原网页人工验证，等待上限 {timeout} 秒')
    if cancel and cancel():
        log('[captcha] 人工验证已取消')
        return False
    page.bring_to_front()
    closed_at = None
    while time.monotonic() < deadline:
        if cancel and cancel():
            result = '已取消'
            break
        if passed():
            log(f'[captcha] 站点验证已确认，耗时 {time.monotonic() - start:.1f} 秒')
            return True
        if visible(page):
            closed_at = None
        elif closed_at is None:
            closed_at = time.monotonic()
        elif time.monotonic() - closed_at >= 3:
            result = '弹窗关闭，未确认通过'
            break
        time.sleep(0.25)
    else:
        result = '等待超时'
    log(f'[captcha] {label}人工验证结束：{result}，耗时 {time.monotonic() - start:.1f} 秒')
    return False
