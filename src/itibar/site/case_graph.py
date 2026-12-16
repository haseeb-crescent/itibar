"""Render the small Mermaid subset written by cases.case.sec_tree, offline."""
import json
import re
import subprocess

from markupsafe import Markup

from itibar.site.pages import markdown


def graph(block):
    colors = dict(hub="#f4d58d", cl="#9fd3c7", pcl="#d8eee8", dive="#f2b8b5")
    fills = {}
    for nodes, role in re.findall(r"^  class ([\w,]+) (\w+)$", block, re.M):
        fills.update(dict.fromkeys(nodes.split(","), colors[role]))
    nodes = re.findall(r'^  (\w+)\["(.*?)<br/>(\d+)"\]$', block, re.M)
    edges = re.findall(r"^  (\w+) -->\|(\d+)\| (\w+)$", block, re.M)
    if not nodes or not edges or block.count("-->") != len(edges) or block.count("<br/>") != len(nodes):
        raise ValueError("Unknown case diagram syntax")
    dot = ['digraph {', 'graph [rankdir=LR, bgcolor="#fbf8ef", pad=0.2]',
           'node [shape=box, style="rounded,filled", color="#355e53", fontname="Arial"]',
           'edge [color="#635f58", arrowsize=0.6, fontsize=11]']
    for ident, name, count in nodes:
        text = json.dumps(f"{name}\n{count}", ensure_ascii=False)
        dot.append(f'{ident} [label={text}, fillcolor="{fills.get(ident, "white")}"]')
    for teacher, n, student in edges:
        dot.append(f'{teacher} -> {student} [label="{n}"]')
    return subprocess.run(["dot", "-Tsvg"], input="\n".join([*dot, "}"]).encode(),
                          check=True, capture_output=True, timeout=30).stdout


def case_content(body, origin, root, folder):
    parts = re.split(r"(?ms)^```mermaid\n(.*?)^```$", body)
    if len(parts) == 1:
        return markdown(body, origin, root)
    before, code, after = parts
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "tree.svg").write_bytes(graph(code))
    tree = Markup('<figure class=case-tree><a href="tree.svg"><img src="tree.svg" '
                  'alt="Transmission tree with chain counts from teacher to student"></a>'
                  '<figcaption><a href="tree.svg">Open the tree at full size</a></figcaption></figure>')
    return markdown(before, origin, root) + tree + markdown(after, origin, root)
