"""
canvas_gen.py — generates Obsidian .canvas files for target relationship maps
"""

import json
from pathlib import Path
from modules.helpers import slug, now, target_dir
from modules.meta import list_targets, load_meta
from modules.config import BASE_DIR, TARGETS_DIR


# Node dimensions
NODE_W = 260
NODE_H = 120
H_GAP = 120
V_GAP = 100


def _node(node_id: str, x: int, y: int, label: str, color: str = "") -> dict:
    node = {
        "id": node_id,
        "type": "text",
        "x": x,
        "y": y,
        "width": NODE_W,
        "height": NODE_H,
        "text": label,
    }
    if color:
        node["color"] = color
    return node


def _file_node(node_id: str, x: int, y: int, file_path: str, color: str = "") -> dict:
    node = {
        "id": node_id,
        "type": "file",
        "x": x,
        "y": y,
        "width": NODE_W,
        "height": NODE_H,
        "file": file_path,
    }
    if color:
        node["color"] = color
    return node


def _edge(edge_id: str, from_id: str, to_id: str, label: str = "") -> dict:
    edge = {
        "id": edge_id,
        "fromNode": from_id,
        "fromSide": "right",
        "toNode": to_id,
        "toSide": "left",
    }
    if label:
        edge["label"] = label
    return edge


def generate_target_canvas(target_name: str, meta: dict):
    """
    Generate a .canvas file for a single target showing all their
    linked entities: emails, domains, social, breaches, relationships.
    """
    nodes = []
    edges = []
    x, y = 0, 0

    target_slug = slug(target_name)
    target_id = f"target-{target_slug}"

    # Central target node
    facts = meta.get("facts", {})
    label_lines = [f"## {meta.get('name', target_name)}"]
    if facts.get("Age"):
        label_lines.append(f"Age: {facts['Age']}")
    if facts.get("Location"):
        label_lines.append(f"Location: {facts['Location']}")
    if facts.get("Employer"):
        label_lines.append(f"Employer: {facts['Employer']}")

    nodes.append(_node(target_id, x, y, "\n".join(label_lines), color="6"))

    col_x = x + NODE_W + H_GAP
    row_y = y

    # Emails
    emails = meta.get("emails", [])
    if emails:
        section_id = f"{target_slug}-emails-header"
        nodes.append(_node(section_id, col_x, row_y, "### Emails", color="3"))
        edges.append(_edge(f"e-{target_slug}-emails", target_id, section_id, "emails"))
        for i, e in enumerate(emails):
            nid = f"{target_slug}-email-{i}"
            verified = "verified" if e.get("verified") else "unconfirmed"
            nodes.append(_node(nid, col_x + NODE_W + H_GAP, row_y + i * (NODE_H + V_GAP),
                               f"`{e['email']}`\n{e.get('source','?')} — {verified}"))
            edges.append(_edge(f"e-{nid}", section_id, nid))
        row_y += len(emails) * (NODE_H + V_GAP) + V_GAP

    # Social
    social = meta.get("social", [])
    if social:
        section_id = f"{target_slug}-social-header"
        nodes.append(_node(section_id, col_x, row_y, "### Social Media", color="4"))
        edges.append(_edge(f"e-{target_slug}-social", target_id, section_id, "social"))
        for i, s in enumerate(social):
            nid = f"{target_slug}-social-{i}"
            nodes.append(_node(nid, col_x + NODE_W + H_GAP, row_y + i * (NODE_H + V_GAP),
                               f"{s['platform']}\n@{s.get('username','')}"))
            edges.append(_edge(f"e-{nid}", section_id, nid))
        row_y += len(social) * (NODE_H + V_GAP) + V_GAP

    # Domains
    domains = meta.get("domains", [])
    if domains:
        section_id = f"{target_slug}-domains-header"
        nodes.append(_node(section_id, col_x, row_y, "### Domains", color="1"))
        edges.append(_edge(f"e-{target_slug}-domains", target_id, section_id, "domains"))
        for i, d in enumerate(domains):
            nid = f"{target_slug}-domain-{i}"
            nodes.append(_node(nid, col_x + NODE_W + H_GAP, row_y + i * (NODE_H + V_GAP),
                               f"`{d['domain']}`\n{d.get('type','?')} — {d.get('source','?')}"))
            edges.append(_edge(f"e-{nid}", section_id, nid))
        row_y += len(domains) * (NODE_H + V_GAP) + V_GAP

    # Breaches
    breaches = meta.get("breaches", [])
    if breaches:
        section_id = f"{target_slug}-breaches-header"
        nodes.append(_node(section_id, col_x, row_y, "### Breaches", color="1"))
        edges.append(_edge(f"e-{target_slug}-breaches", target_id, section_id, "breaches"))
        for i, b in enumerate(breaches):
            nid = f"{target_slug}-breach-{i}"
            nodes.append(_node(nid, col_x + NODE_W + H_GAP, row_y + i * (NODE_H + V_GAP),
                               f"{b['name']}\n{b.get('date','?')} — {b.get('data_types','?')}"))
            edges.append(_edge(f"e-{nid}", section_id, nid))
        row_y += len(breaches) * (NODE_H + V_GAP) + V_GAP

    # Relationships
    relationships = meta.get("relationships", [])
    if relationships:
        section_id = f"{target_slug}-rels-header"
        nodes.append(_node(section_id, col_x, row_y, "### Relationships", color="5"))
        edges.append(_edge(f"e-{target_slug}-rels", target_id, section_id, "relationships"))
        for i, r in enumerate(relationships):
            nid = f"{target_slug}-rel-{i}"
            p = r.get("person", {})
            name = p.get("name", r.get("target", "Unknown"))
            facts = p.get("facts", {})
            label = f"{name}\n{r.get('type', '?')}"
            if facts.get("Location"):
                label += f"\n{facts['Location']}"
            nodes.append(_node(nid, col_x + NODE_W + H_GAP, row_y + i * (NODE_H + V_GAP), label))
            edges.append(_edge(f"e-{nid}", section_id, nid, r.get("type", "")))
        row_y += len(relationships) * (NODE_H + V_GAP) + V_GAP

    canvas = {"nodes": nodes, "edges": edges}
    out_path = target_dir(target_name) / f"{target_slug}.canvas"
    out_path.write_text(json.dumps(canvas, indent=2))
    return out_path


def generate_global_canvas():
    """
    Generate a master .canvas file showing all targets and
    their relationships to each other.
    """
    targets = list_targets()
    # No early return when there are no targets: we still write an empty
    # canvas so deleted targets don't linger in the network graph.

    nodes = []
    edges = []

    # Layout targets in a grid
    cols = 3
    for i, t in enumerate(targets):
        meta = load_meta(t)
        name = meta.get("name", t)
        col = i % cols
        row = i // cols
        x = col * (NODE_W + H_GAP * 3)
        y = row * (NODE_H + V_GAP * 3)

        nid = f"global-{t}"
        facts = meta.get("facts", {})
        label_lines = [f"## {name}"]
        if facts.get("Age"):
            label_lines.append(f"Age: {facts['Age']}")
        if facts.get("Location"):
            label_lines.append(f"Location: {facts['Location']}")
        if facts.get("Employer"):
            label_lines.append(f"Employer: {facts['Employer']}")

        nodes.append(_node(nid, x, y, "\n".join(label_lines), color="6"))

    # Draw relationship edges between targets
    name_to_target = {load_meta(t).get("name", t): t for t in targets}
    edge_seen = set()

    for i, t in enumerate(targets):
        meta = load_meta(t)
        from_id = f"global-{t}"
        for r in meta.get("relationships", []):
            p = r.get("person", {})
            name = p.get("name", r.get("target", ""))
            linked_slug = name_to_target.get(name)
            if linked_slug:
                to_id = f"global-{linked_slug}"
                edge_key = tuple(sorted([from_id, to_id]))
                if edge_key not in edge_seen:
                    edge_seen.add(edge_key)
                    eid = f"global-edge-{t}-{linked_slug}"
                    edges.append(_edge(eid, from_id, to_id, r.get("type", "")))

    canvas = {"nodes": nodes, "edges": edges}
    out_path = BASE_DIR / "network.canvas"
    out_path.write_text(json.dumps(canvas, indent=2))
    return out_path
