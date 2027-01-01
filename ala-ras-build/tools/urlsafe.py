# -*- coding: utf-8 -*-
"""ترميز الرابط قبل أي طلب — مكان واحد، بدل نسخة في كل ملف.

2027-01-01: رابط فيه عربي خام بيرمي UnicodeEncodeError جوّه urllib.request.Request،
والاستثناء بيتسجل `other` — يعني «ما قسناش» بيتقرا «فشل». قاس: alittihad · kooora · youm7
رجّعوا نص بعد الترميز وفشلوا قبله.

بترمّز المسار بس. الـscheme والـhost والـquery بيفضلوا زي ما هما.
`%` آمنة، فالرابط المرمّز أصلًا مابيتلمسش — مفيش ترميز مزدوج.
"""
import urllib.parse


def encode_url(url):
    """رجّع نفس الرابط بمسار مرمّز. آمن على المرمّز أصلًا (مش بيعمل ترميز مزدوج)."""
    if not isinstance(url, str) or not url:
        return url
    try:
        sp = urllib.parse.urlsplit(url)
    except ValueError:
        return url
    if not sp.scheme or not sp.netloc:
        return url
    try:
        path = urllib.parse.quote(sp.path, safe="/%")
    except Exception:
        return url
    return urllib.parse.urlunsplit((sp.scheme, sp.netloc, path, sp.query, sp.fragment))
