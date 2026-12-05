"""OpenAPI JSON을 엔드포인트 / 스키마 / 에러코드 단위 청크로 분할한다.

청크 ID 형식: `파일:METHOD /path`, `파일:schema 이름`, `파일:error 코드`
"""
from __future__ import annotations
import json
from dataclasses import dataclass
from pathlib import Path

METHODS = ("get", "post", "put", "patch", "delete")


@dataclass(frozen=True)
class Chunk:
    id: str
    kind: str   # endpoint | schema | error
    title: str
    text: str


def _ref_name(schema: dict) -> str:
    return schema.get("$ref", "").rsplit("/", 1)[-1]


def _fields(spec: dict, name: str) -> str:
    sch = spec.get("components", {}).get("schemas", {}).get(name, {})
    req = set(sch.get("required", []))
    return ", ".join(f"{k}{'(필수)' if k in req else ''}" for k in sch.get("properties", {}))


# 하나의 HTTP 메서드·경로를 인용 가능한 단위로 만든다. 요청과 응답의 단서를 같은 청크에 두어 문서 전체 대신 해당 엔드포인트를 근거로 제시할 수 있다.
def _endpoint(spec: dict, file: str, path: str, method: str, op: dict) -> Chunk:
    head = f"{method.upper()} {path}"
    lines = [op.get("summary", ""), op.get("description", "")]
    for p in op.get("parameters", []):
        need = "필수" if p.get("required") else "선택"
        typ = p.get("schema", {}).get("type", "")
        lines.append(f"파라미터 {p['name']} ({p['in']}, {need}, {typ}): {p.get('description', '')}")
    body = op.get("requestBody", {}).get("content", {}).get("application/json", {})
    ref = _ref_name(body.get("schema", {}))
    if ref:
        lines.append(f"요청 본문 스키마 {ref}: 필드 {_fields(spec, ref)}")
    for code, r in op.get("responses", {}).items():
        lines.append(f"응답 {code}: {r.get('description', '')}")
    return Chunk(f"{file}:{head}", "endpoint", head, "\n".join(l for l in lines if l))


def _schema(file: str, name: str, sch: dict) -> Chunk:
    req = set(sch.get("required", []))
    lines = [f"{name}: {sch.get('description', '')}"]
    for k, v in sch.get("properties", {}).items():
        need = "필수" if k in req else "선택"
        lines.append(f"필드 {k} ({v.get('type', '')}, {need}): {v.get('description', '')}")
        if "enum" in v:
            lines.append(f"{k} 허용 값: {', '.join(v['enum'])}")
    return Chunk(f"{file}:schema {name}", "schema", f"schema {name}", "\n".join(lines))


# OpenAPI의 paths, components.schemas, 프로젝트 전용 x-errors에서 각각 다른 종류의 청크를 만든다. 각 청크 ID는 파일명과 항목을 포함해 검색 후 근거를 다시 찾을 수 있다.
def load_spec(path: str | Path) -> list[Chunk]:
    p = Path(path)
    spec = json.loads(p.read_text(encoding="utf-8"))
    file, out = p.name, []
    for route, ops in spec.get("paths", {}).items():
        for m in METHODS:
            if m in ops:
                out.append(_endpoint(spec, file, route, m, ops[m]))
    for name, sch in spec.get("components", {}).get("schemas", {}).items():
        out.append(_schema(file, name, sch))
    for e in spec.get("x-errors", []):
        out.append(Chunk(f"{file}:error {e['code']}", "error", f"error {e['code']}",
                         f"에러코드 {e['code']} (HTTP {e['http']}): {e['description']}"))
    return out


def load_chunks(root: str | Path) -> list[Chunk]:
    out: list[Chunk] = []
    for p in sorted(Path(root).glob("*.json")):
        out.extend(load_spec(p))
    return out
