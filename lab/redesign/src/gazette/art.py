"""公報版的圖樣只有一個：圈選章。自己畫的，用在「目前位置、已選取、確定出席」。"""
from urllib.parse import quote


def stamp(color, o=1):
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40' fill='none' stroke='{color}' stroke-opacity='{o}' stroke-linecap='round'>"
           "<g transform='rotate(-14 20 20)'><circle cx='20' cy='20' r='15.6' stroke-width='4.8'/><path d='M20 6V34M20 19.5 30.5 28' stroke-width='4.4'/></g></svg>")
    return 'url("data:image/svg+xml,' + quote(svg, safe="/:=' ,.-()").replace('#', '%23') + '")'


def css_vars(color):
    return f'--stamp:{stamp(color)};--ghost:{stamp(color, .38)};'
