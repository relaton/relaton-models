#!/usr/bin/env python3
"""Generate the Relaton RDF artifacts from the LML models (relaton-models#9,
relaton/relaton-api-js#180).

Single source: the LML (the same `collect()` the JSON Schema generator
reads). The ontology (OWL, Turtle) and the JSON-LD context are derived
artifacts — never hand-written.

Outputs:
  relaton/schema/relaton-ontology.ttl
  relaton/schema/relaton-context.jsonld
"""
import json
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generate_schema as gs  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
NS = "https://relaton.org/ontology#"
ONTOLOGY = "https://relaton.org/ontology"

XSD = {
    "String": "xsd:string",
    "Text": "xsd:string",
    "Integer": "xsd:integer",
    "Boolean": "xsd:boolean",
    "Float": "xsd:double",
    "Date": "xsd:date",
    "DateTime": "xsd:dateTime",
}


def esc(text):
    """A Turtle string literal's content."""
    return str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")


def iri(name):
    return f"<{NS}{name}>"


def generate(types):
    classes = sorted(n for n, v in types.items() if v["kind"] == "class")
    enums = sorted(n for n, v in types.items() if v["kind"] == "enum")
    class_names = set(classes)
    enum_names = set(enums)

    lines = []
    lines.append("# Relaton ontology — OWL in Turtle.")
    lines.append("#")
    lines.append("# Generated from the Relaton LML models (relaton/relaton-models)")
    lines.append("# by tools/generate_rdf.py — do not edit; run `rake schema`.")
    lines.append("")
    lines.append("@prefix owl: <http://www.w3.org/2002/07/owl#> .")
    lines.append("@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .")
    lines.append("@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .")
    lines.append("@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .")
    lines.append("")
    lines.append(f"<{ONTOLOGY}> a owl:Ontology ;")
    lines.append('    rdfs:label "Relaton ontology" ;')
    lines.append(
        '    rdfs:comment "The Relaton bibliographic model, generated from the '
        "LML models (relaton/relaton-models). Every class, enumeration, "
        'enumeration member and property derives from the LML declarations." .'
    )
    lines.append("")

    lines.append("### Classes")
    lines.append("")
    for name in classes:
        out = [f"{iri(name)} a owl:Class", f'    rdfs:label "{esc(name)}"']
        parent = types[name].get("parent")
        if parent and parent in class_names:
            out.append(f"    rdfs:subClassOf {iri(parent)}")
        lines.append(" ;\n".join(out) + " .")
        lines.append("")

    lines.append("### Enumerations")
    lines.append("")
    for name in enums:
        lines.append(
            f"{iri(name)} a owl:Class ;\n"
            f'    rdfs:label "{esc(name)}" .'
        )
        for value in types[name].get("values", []):
            member = f"{NS}{name}/{quote(str(value), safe='')}"
            lines.append(
                f"<{member}> a {iri(name)} ;\n"
                f'    rdfs:label "{esc(value)}" .'
            )
        lines.append("")

    # Properties: one property per attribute name. An attribute declared in
    # several classes has a union domain and a union range.
    attrs = {}
    for name in classes:
        for aname, atype, _card in types[name]["attrs"]:
            entry = attrs.setdefault(aname, {"owners": [], "types": []})
            if name not in entry["owners"]:
                entry["owners"].append(name)
            if atype not in entry["types"]:
                entry["types"].append(atype)

    lines.append("### Properties")
    lines.append("")
    for aname in sorted(attrs):
        entry = attrs[aname]
        ranges = entry["types"]

        def range_term(t):
            if t in class_names or t in enum_names:
                return iri(t)
            return XSD.get(t)

        object_ranges = [range_term(t) for t in ranges if range_term(t)]
        is_object = any(t in class_names or t in enum_names for t in ranges)
        kind = "owl:ObjectProperty" if is_object else "owl:DatatypeProperty"
        out = [f"{iri(aname)} a {kind}", f'    rdfs:label "{esc(aname)}"']

        owners = entry["owners"]
        if len(owners) == 1:
            out.append(f"    rdfs:domain {iri(owners[0])}")
        else:
            members = " ".join(iri(o) for o in owners)
            out.append(
                f"    rdfs:domain [ a owl:Class ; owl:unionOf ( {members} ) ]"
            )
        if object_ranges:
            uniq = sorted(set(object_ranges))
            if len(uniq) == 1:
                out.append(f"    rdfs:range {uniq[0]}")
            else:
                members = " ".join(uniq)
                out.append(
                    f"    rdfs:range [ a owl:Class ; owl:unionOf ( {members} ) ]"
                )
        lines.append(" ;\n".join(out) + " .")
        lines.append("")

    ttl = "\n".join(lines).rstrip() + "\n"

    context = {
        "@context": {
            "@vocab": NS,
            "relaton": NS,
            "xsd": "http://www.w3.org/2001/XMLSchema#",
            "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
            "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
            "owl": "http://www.w3.org/2002/07/owl#",
            "class": "@type",
            "id": "@id",
        }
    }
    ctx = json.dumps(context, indent=2, ensure_ascii=False) + "\n"
    return ttl, ctx, len(classes), len(enums), len(attrs)


def main():
    types = gs.collect()
    ttl, ctx, ncls, nenum, nprop = generate(types)
    out = ROOT / "relaton" / "schema"
    out.mkdir(parents=True, exist_ok=True)
    (out / "relaton-ontology.ttl").write_text(ttl, encoding="utf-8")
    (out / "relaton-context.jsonld").write_text(ctx, encoding="utf-8")
    print(
        f"ontology: {ncls} classes, {nenum} enumerations, {nprop} properties "
        f"-> {out / 'relaton-ontology.ttl'}"
    )
    print(f"context -> {out / 'relaton-context.jsonld'}")


if __name__ == "__main__":
    main()
