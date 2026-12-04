"""A small Markdown renderer for local orders, evidence and proposals."""

import re
from html import escape, unescape
from urllib.parse import urlsplit


INLINE = re.compile(
    r"\x60([^\x60]+)\x60|\[([^\]]+)\]\((?:&lt;([^>]*?)&gt;|([^\s)]+))\)|\*\*(.+?)\*\*"
)
HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
LIST_ITEM = re.compile(r"^\s*(?:(?P<number>\d+)[.)]|[-+*])\s+(?P<body>.+)$")
FENCE = re.compile(r"^\s*(\x60{3,}|~{3,})(.*)$")


def web_link(target: str) -> str | None:
    try:
        url = urlsplit(target)
    except ValueError:
        return None
    if url.scheme in ("http", "https") and url.netloc:
        return target
    return None


def inline(text: str, link=web_link) -> str:
    def replace(match):
        code, label, angled, plain, bold = match.groups()
        if code is not None:
            return f"<code>{code}</code>"
        if bold is not None:
            return f"<strong>{bold}</strong>"
        target = link(unescape(angled or plain or ""))
        if target is None:
            return f"<span>{label}</span>"
        return f'<a href="{escape(target, quote=True)}">{label}</a>'

    return INLINE.sub(replace, escape(text, quote=False))


def heading_id(title: str) -> str:
    return re.sub(r"[^\w -]", "", title.casefold()).strip().replace(" ", "-")


def table_cells(line: str) -> list[str]:
    line = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", line)]


def table_at(lines: list[str], index: int) -> tuple[list[str], list[list[str]], int] | None:
    if index + 1 >= len(lines) or "|" not in lines[index]:
        return None
    header, separator = map(table_cells, lines[index:index + 2])
    if len(header) != len(separator) or not all(re.fullmatch(r":?-{3,}:?", cell) for cell in separator):
        return None
    end = index + 2
    rows = []
    while end < len(lines) and "|" in lines[end] and lines[end].strip():
        cells = table_cells(lines[end])
        if len(cells) != len(header):
            break
        rows.append(cells)
        end += 1
    return header, rows, end


def render(markdown: str, link=web_link, step_status: dict | None = None) -> str:
    lines = markdown.splitlines()
    items = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        fence = FENCE.match(line)
        heading = HEADING.match(line)
        table = table_at(lines, i)
        item = LIST_ITEM.match(line)
        if fence:
            mark = fence[1]
            end = i + 1
            while end < len(lines) and not re.fullmatch(rf"\s*{mark[0]}{{{len(mark)},}}\s*", lines[end]):
                end += 1
            code = escape("\n".join(lines[i + 1:end]))
            items.append(f"<pre><code>{code}</code></pre>")
            i = end + 1
        elif heading:
            level, title = len(heading[1]), heading[2]
            items.append(f'<h{level} id="{heading_id(title)}">{inline(title, link)}</h{level}>')
            i += 1
        elif table:
            header, rows, i = table
            if step_status is not None and header[0] == "顺序":
                if "状态" not in header:
                    header.append("状态")
                    rows = [row + [""] for row in rows]
                status_column = header.index("状态")
                for row in rows:
                    row[status_column] = step_status.get(row[0], "未开始")
            tags = ["<tr>" + "".join(f"<th>{inline(cell, link)}</th>" for cell in header) + "</tr>"]
            for row in rows:
                tags.append("<tr>" + "".join(f"<td>{inline(cell, link)}</td>" for cell in row) + "</tr>")
            items.append('<div class="table-wrap"><table><thead>' + tags[0] + "</thead><tbody>"
                         + "".join(tags[1:]) + "</tbody></table></div>")
        elif item:
            tag = "ol" if item["number"] else "ul"
            start = f' start="{int(item["number"])}"' if item["number"] else ""
            items.append(f"<{tag}{start}>")
            while item and bool(item["number"]) == (tag == "ol"):
                items.append(f'<li>{inline(item["body"], link)}</li>')
                i += 1
                item = LIST_ITEM.match(lines[i]) if i < len(lines) else None
            items.append(f"</{tag}>")
        else:
            paragraph = [line]
            i += 1
            while i < len(lines) and lines[i].strip() and not (
                HEADING.match(lines[i]) or LIST_ITEM.match(lines[i]) or FENCE.match(lines[i]) or table_at(lines, i)
            ):
                paragraph.append(lines[i])
                i += 1
            items.append(f"<p>{inline(' '.join(paragraph), link)}</p>")
    return "\n".join(items)
