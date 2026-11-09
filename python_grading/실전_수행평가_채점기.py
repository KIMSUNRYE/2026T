from __future__ import annotations

import argparse
import ast
import copy
import difflib
import hashlib
import json
import os
import re
import sys
import textwrap
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


FORM_TO_CANONICAL = {
    "홀수형": {i: i for i in range(1, 11)},
    "짝수형": {1: 3, 2: 10, 3: 6, 4: 9, 5: 1, 6: 2, 7: 8, 8: 7, 9: 4, 10: 5},
}

QUESTION_DESCRIPTIONS = {
    1: "화씨 온도를 format()으로 출력",
    2: "실수를 int()로 정수 변환",
    3: "인구수를 f-string과 천 단위 쉼표로 출력",
    4: "지구 평균 반지름을 % 서식으로 출력",
    5: "sep으로 두 문자열 사이에 ♥ 출력",
    6: "일수를 주·일로 계산",
    7: "end로 두 print문을 한 줄에 출력",
    8: "출생 연도로 나이 계산",
    9: "구매액·회원 등급으로 무료 배송 판정",
    10: "문자열 반복과 연결로 보고서 제목 완성",
}

DEFAULT_CRITERIA = {
    1: [("format() 이용", 1)],
    2: [("정수 형변환", 1)],
    3: [("population 정수값", 1), ("f-string 활용", 1), ("천 단위 쉼표", 1)],
    4: [("서식지정자 이용", 1), ("소수 이하 1자리", 1)],
    5: [("print sep", 1)],
    6: [("몫·나머지 연산", 1)],
    7: [("print end", 1)],
    8: [("형변환하여 나이 계산", 1)],
    9: [("비교·논리 연산", 1)],
    10: [("문자열 연산", 1)],
}


def make_default_rules() -> dict[str, dict]:
    return {
        str(number): {
            "problem": QUESTION_DESCRIPTIONS[number],
            "criteria": [
                {
                    "id": f"builtin-{number}-{index}",
                    "label": label,
                    "points": points,
                    "builtin_label": label,
                    "reference_answer": "",
                    "reference_indent": 0,
                    "alternatives": [],
                    "penalty_answers": [],
                }
                for index, (label, points) in enumerate(DEFAULT_CRITERIA[number], 1)
            ],
        }
        for number in range(1, 11)
    }


def rules_file_path(assessment_id: str = "legacy") -> Path:
    base = Path(os.environ.get("APPDATA", Path.home())) / "PythonGrading"
    if assessment_id == "legacy":
        return base / "grading_rules.json"
    return base / f"grading_rules_{assessment_id}.json"


def normalize_rules(payload: object, defaults: dict[str, dict] | None = None) -> dict[str, dict]:
    defaults = copy.deepcopy(defaults or make_default_rules())
    if not isinstance(payload, dict):
        return defaults
    normalized: dict[str, dict] = {}
    for key in sorted(defaults, key=lambda value: int(value)):
        number = int(key)
        source = payload.get(key, {})
        if not isinstance(source, dict):
            source = {}
        criteria = []
        raw_criteria = source.get("criteria", [])
        default_criteria = defaults[key].get("criteria", [])
        defaults_by_id = {
            str(item.get("id", "")): item for item in default_criteria if isinstance(item, dict)
        }
        if isinstance(raw_criteria, list):
            for index, item in enumerate(raw_criteria):
                if not isinstance(item, dict):
                    continue
                label = str(item.get("label", "")).strip()
                try:
                    points = max(1, int(float(item.get("points", 1))))
                except (TypeError, ValueError):
                    points = 1
                if not label:
                    continue
                fallback = defaults_by_id.get(str(item.get("id", "")), {})
                if not fallback and index < len(default_criteria):
                    fallback = default_criteria[index]
                alternatives = item.get("alternatives", [])
                if not isinstance(alternatives, list):
                    alternatives = []
                penalty_answers = item.get("penalty_answers", [])
                if not isinstance(penalty_answers, list):
                    penalty_answers = []
                normalized_penalties = []
                for penalty in penalty_answers:
                    if isinstance(penalty, str):
                        pattern = penalty.strip()
                        description = "등록된 감점답안"
                        deduction = 1
                    elif isinstance(penalty, dict):
                        pattern = str(penalty.get("pattern", "")).strip()
                        description = str(penalty.get("description", "")).strip()
                        try:
                            deduction = max(1, int(penalty.get("deduction", 1)))
                        except (TypeError, ValueError):
                            deduction = 1
                    else:
                        continue
                    if pattern:
                        normalized_penalties.append({
                            "pattern": pattern,
                            "description": description or "등록된 감점답안",
                            "deduction": deduction,
                        })
                criteria.append({
                    "id": str(item.get("id") or f"custom-{number}-{index}-{uuid.uuid4().hex[:8]}"),
                    "label": label,
                    "points": points,
                    "builtin_label": str(item.get("builtin_label", "")).strip(),
                    "reference_answer": str(
                        item.get("reference_answer") or fallback.get("reference_answer", "")
                    ).strip(),
                    "reference_indent": max(0, int(
                        item.get("reference_indent", fallback.get("reference_indent", 0)) or 0
                    )),
                    "alternatives": [str(value).strip() for value in alternatives if str(value).strip()],
                    "penalty_answers": normalized_penalties,
                })
        normalized[key] = {
            "problem": str(source.get("problem") or defaults[key]["problem"]).strip(),
            "criteria": criteria or copy.deepcopy(defaults[key]["criteria"]),
        }
    return normalized


def load_rules(
    assessment_id: str = "legacy", defaults: dict[str, dict] | None = None,
) -> dict[str, dict]:
    defaults = defaults or make_default_rules()
    path = rules_file_path(assessment_id)
    if not path.exists():
        return copy.deepcopy(defaults)
    try:
        return normalize_rules(json.loads(path.read_text(encoding="utf-8")), defaults)
    except (OSError, ValueError):
        return copy.deepcopy(defaults)


def save_rules(
    rules: dict[str, dict], assessment_id: str = "legacy",
    defaults: dict[str, dict] | None = None,
) -> None:
    path = rules_file_path(assessment_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(normalize_rules(rules, defaults), ensure_ascii=False, indent=2), encoding="utf-8",
    )


def question_max(rules: dict[str, dict], canonical: int) -> int:
    return sum(int(item.get("points", 0)) for item in rules[str(canonical)]["criteria"])


def total_max(rules: dict[str, dict]) -> int:
    return sum(question_max(rules, int(number)) for number in rules)


@dataclass
class CriterionResult:
    label: str
    earned: int
    maximum: int
    reason: str


@dataclass
class QuestionResult:
    form_number: int
    canonical_number: int
    criteria: list[CriterionResult] = field(default_factory=list)

    @property
    def earned(self) -> int:
        return sum(item.earned for item in self.criteria)

    @property
    def maximum(self) -> int:
        return sum(item.maximum for item in self.criteria)


@dataclass
class StudentResult:
    filename: str
    student_id: str
    name: str
    exam_type: str
    questions: list[QuestionResult]
    notes: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(question.earned for question in self.questions)


@dataclass
class AssessmentSpec:
    assessment_id: str
    mode: str
    question_ids: list[int]
    default_rules: dict[str, dict]
    answer_units: dict[int, str]
    reference_prompts: dict[int, str]
    selected_type: str

    @property
    def question_count(self) -> int:
        return len(self.question_ids)


def read_text(path: str | Path) -> str:
    raw = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "cp949", "utf-8"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


PROMPT_MARKER = re.compile(
    r"(?m)^[ \t]*#+[ \t]*(\d+)\.[ \t]*(?:\((\d+)점\))?[ \t]*(.*)$"
)


def extract_question_units(text: str) -> dict[int, str]:
    matches = list(PROMPT_MARKER.finditer(text))
    if not matches:
        return extract_sections(text)
    units: dict[int, str] = {}
    for index, match in enumerate(matches):
        number = int(match.group(1))
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        units[number] = text[match.start():end]
    return units


def question_prompt(unit: str) -> str:
    match = PROMPT_MARKER.search(unit)
    if not match:
        return ""
    return re.sub(r"\s+", " ", match.group(3)).strip()


def split_code_and_comment(line: str) -> tuple[str, str]:
    quote = None
    escaped = False
    for index, char in enumerate(line):
        if escaped:
            escaped = False
        elif char == "\\" and quote:
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char == "#":
            return line[:index].rstrip(), line[index + 1:].strip()
    return line.rstrip(), ""


def leading_indent_width(line: str) -> int:
    prefix = line[:len(line) - len(line.lstrip(" \t"))]
    return len(prefix.expandtabs(4))


def criteria_from_answer_unit(number: int, unit: str) -> list[dict]:
    criteria: list[dict] = []
    labels_seen: Counter[str] = Counter()
    for raw_line in unit.splitlines():
        candidate = raw_line
        if raw_line.lstrip().startswith("#"):
            candidate = commented_code_candidate(raw_line) or ""
        code_with_indent, comment = split_code_and_comment(candidate)
        reference_indent = leading_indent_width(code_with_indent)
        code = code_with_indent.strip()
        if not code or "[문제" in code or not re.search(r"\d+\s*점", comment):
            continue
        point_segments = [
            segment.strip() for segment in re.split(r"[,，]", comment)
            if re.search(r"\d+\s*점", segment)
        ]
        if not point_segments:
            point_segments = [comment]
        for segment in point_segments:
            point_match = re.search(r"(\d+)\s*점", segment)
            if not point_match:
                continue
            points = int(point_match.group(1))
            label = re.sub(r"\d+\s*점.*$", "", segment).strip(" ():-")
            label = label or "정답 코드"
            labels_seen[label] += 1
            display_label = label
            if labels_seen[label] > 1:
                display_label = f"{label} {labels_seen[label]}"
            criteria.append({
                "id": f"reference-{number}-{len(criteria) + 1}",
                "label": display_label,
                "points": points,
                "builtin_label": "",
                "reference_answer": code,
                "reference_indent": reference_indent,
                "alternatives": [],
                "penalty_answers": [],
            })
    return criteria


def build_assessment_spec(answer_path: str | Path, paper_path: str | Path) -> AssessmentSpec:
    answer_text = read_text(answer_path)
    paper_text = read_text(paper_path)
    answer_units = extract_question_units(answer_text)
    paper_units = extract_question_units(paper_text)
    if not answer_units:
        raise ValueError("정답 파일에서 '[문제 N]' 또는 번호가 붙은 문제를 찾지 못했습니다.")
    question_ids = sorted(answer_units)
    digest = hashlib.sha256(
        (Path(answer_path).name + "\n" + answer_text + "\n" + paper_text).encode("utf-8")
    ).hexdigest()[:16]
    legacy = len(question_ids) == 10 and "fahrenheit" in answer_text and "population" in answer_text
    if legacy:
        defaults = make_default_rules()
        mode = "legacy"
    else:
        defaults = {}
        for number in question_ids:
            prompt = question_prompt(answer_units[number]) or f"문제 {number}"
            criteria = criteria_from_answer_unit(number, answer_units[number])
            if not criteria:
                raise ValueError(f"정답 파일의 {number}번 문제에서 'N점' 채점 주석을 찾지 못했습니다.")
            defaults[str(number)] = {"problem": prompt, "criteria": criteria}
        mode = "reference"
    prompts = {
        number: question_prompt(answer_units[number])
        or question_prompt(paper_units.get(number, ""))
        or defaults[str(number)]["problem"]
        for number in question_ids
    }
    selected_type = detect_type(answer_path, answer_text, extract_sections(answer_text))
    return AssessmentSpec(
        digest, mode, question_ids, defaults, answer_units, prompts, selected_type,
    )


def normalize_prompt(value: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]+", "", value).lower()


def match_reference_question(unit: str, assessment: AssessmentSpec, fallback: int) -> int:
    prompt = normalize_prompt(question_prompt(unit))
    if prompt:
        scored = []
        for number, reference in assessment.reference_prompts.items():
            reference_prompt = normalize_prompt(reference)
            ratio = difflib.SequenceMatcher(None, prompt, reference_prompt).ratio()
            scored.append((ratio, number))
        best_ratio, best_number = max(scored)
        if best_ratio >= 0.55:
            return best_number

    identifiers = set(re.findall(r"\b[A-Za-z_]\w*\b", active_code(unit)))
    best_score = 0.0
    best_number = fallback if fallback in assessment.question_ids else assessment.question_ids[0]
    for number, reference_unit in assessment.answer_units.items():
        reference_ids = set(re.findall(r"\b[A-Za-z_]\w*\b", active_code(reference_unit)))
        if not identifiers or not reference_ids:
            continue
        score = len(identifiers & reference_ids) / len(identifiers | reference_ids)
        if score > best_score:
            best_score = score
            best_number = number
    return best_number


def infer_form_mappings(
    paths: list[Path], assessment: AssessmentSpec,
) -> dict[str, dict[int, int]]:
    votes: dict[str, dict[int, Counter[int]]] = {}
    for path in paths:
        text = read_text(path)
        sections = extract_question_units(text)
        exam_type = detect_type(path, text, extract_sections(text))
        if exam_type == "유형 미확인":
            continue
        type_votes = votes.setdefault(exam_type, {})
        for form_no, unit in sections.items():
            if not 1 <= form_no <= assessment.question_count:
                continue
            canonical = match_reference_question(unit, assessment, form_no)
            type_votes.setdefault(form_no, Counter())[canonical] += 1
    mappings: dict[str, dict[int, int]] = {}
    for exam_type, positions in votes.items():
        mappings[exam_type] = {
            form_no: counter.most_common(1)[0][0]
            for form_no, counter in positions.items() if counter
        }
    return mappings


def infer_type_from_mapping(
    sections: dict[int, str], assessment: AssessmentSpec,
    mappings: dict[str, dict[int, int]],
) -> str:
    observed = {
        form_no: match_reference_question(unit, assessment, form_no)
        for form_no, unit in sections.items()
        if 1 <= form_no <= assessment.question_count
    }
    scored = []
    for exam_type, mapping in mappings.items():
        comparable = [number for number in observed if number in mapping]
        score = sum(observed[number] == mapping[number] for number in comparable)
        scored.append((score, len(comparable), exam_type))
    if not scored:
        return "유형 미확인"
    score, comparable_count, exam_type = max(scored)
    return exam_type if comparable_count and score >= max(2, comparable_count // 2) else "유형 미확인"


def split_code_comment(line: str) -> str:
    quote = None
    escaped = False
    for index, char in enumerate(line):
        if escaped:
            escaped = False
        elif char == "\\" and quote:
            escaped = True
        elif quote:
            if char == quote:
                quote = None
        elif char in ("'", '"'):
            quote = char
        elif char == "#":
            return line[:index]
    return line


def commented_code_candidate(line: str) -> str | None:
    """Restore one leading comment marker only when its content looks like Python."""
    match = re.match(r"^(\s*)#+(.*)$", line)
    if not match:
        return None
    before_hash, content = match.groups()
    # A conventional ``# code`` comment has one separator space, but IDLE's
    # Alt+3 toggle produces ``##    indented_code``.  Removing one space from
    # the latter changes a correct 4/8/12-space indentation into 3/7/11.
    if content.startswith(" ") and not content.startswith("  "):
        content = content[1:]
    if not content.strip() or "[문제" in content:
        return None
    candidate = before_hash + content
    # Ignore a trailing explanation comment while deciding whether a restored
    # compound header (if/for/while/elif) is valid Python.
    stripped = split_code_comment(candidate).strip()
    try:
        ast.parse(stripped)
        return candidate
    except SyntaxError:
        pass

    # Compound statement headers need a temporary body to be parsed in isolation.
    if stripped.endswith(":"):
        try:
            if re.match(r"^(elif\b|else\s*:|except\b|finally\s*:|case\b)", stripped):
                return candidate
            ast.parse(stripped + "\n    pass")
            return candidate
        except SyntaxError:
            pass
    return None


def active_code(block: str) -> str:
    lines = []
    for line in block.splitlines():
        if line.lstrip().startswith("#"):
            restored = commented_code_candidate(line)
            if restored is not None:
                lines.append(restored.rstrip())
            continue
        code = split_code_comment(line).strip()
        if not code or "[문제" in code:
            continue
        lines.append(code)
    return textwrap.dedent("\n".join(lines))


def extract_sections(text: str) -> dict[int, str]:
    marker = re.compile(r"\[문제\s*(\d+)\]")
    matches = list(marker.finditer(text))
    candidates: dict[int, list[str]] = {}
    for index, match in enumerate(matches):
        line_end = text.find("\n", match.end())
        start = len(text) if line_end < 0 else line_end + 1
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        candidates.setdefault(int(match.group(1)), []).append(text[start:end])
    # Prefer the occurrence with the most active source code.
    return {
        number: max(blocks, key=lambda block: len(active_code(block)))
        for number, blocks in candidates.items()
    }


def identify_canonical_question(block: str) -> int | None:
    """Identify the original question from its description, variables, and code."""
    block = active_code(block)
    if not block:
        return None
    signatures = [
        (3, ("population", "인구수", "대한민국 인구")),
        (10, ("complete_title", "decoration", "통합사회 보고서")),
        (6, ("days = 500", "몇 주 몇 일", "71주 3일")),
        (9, ("free_shipping", "total_amount", "무료 배송")),
        (1, ("fahrenheit", "화씨 온도", "화씨로 변환")),
        (2, ("temp_float", "정수형 변환 온도", "24.8을 정수형")),
        (8, ("birth_str", "this_year", "학생 나이")),
        (7, ("고등학교 1학년", "통합과학", "두 개의 독립된 print")),
        (4, ("earth_radius", "평균 반지름", "6371.25")),
        (5, ("first =", "last =", "파이썬은 ♥")),
    ]
    for canonical, tokens in signatures:
        if any(token in block for token in tokens):
            return canonical
    return None


def detect_type(path: str | Path, text: str, sections: dict[int, str]) -> str:
    name = Path(path).name
    form_match = re.search(r"(?:^|[_()])([AB])형(?:[_.)]|$)", name, re.IGNORECASE)
    if form_match:
        return f"{form_match.group(1).upper()}형"
    if re.search(r"(?:_|\))홀(?:[_.)]|$)", name) or re.search(r"홀수형", name):
        return "홀수형"
    if re.search(r"(?:_|\))짝(?:[_.)]|$)", name) or re.search(r"짝수형", name):
        return "짝수형"
    restart = re.search(r"test1\(A형\)_([홀짝])\.py", text)
    if restart:
        return "홀수형" if restart.group(1) == "홀" else "짝수형"
    first = sections.get(1, "")
    if "population" in first or "인구" in first:
        return "짝수형"
    if "fahrenheit" in first or "화씨" in first:
        return "홀수형"
    return "유형 미확인"


def class_prefix_from_folder(folder: Path) -> str:
    prefixes = []
    try:
        for sibling in folder.glob("PC*.py"):
            match = re.search(r"\((\d{5})", sibling.name)
            if match:
                prefixes.append(match.group(1)[:3])
    except OSError:
        return ""
    return Counter(prefixes).most_common(1)[0][0] if prefixes else ""


def identity_from_filename(path: str | Path) -> tuple[str, str, bool]:
    file_path = Path(path)
    inside_match = re.search(r"\(([^)]*?)\)", file_path.name)
    inside = inside_match.group(1).strip() if inside_match else ""

    full = re.match(r"(\d{5})\s*(.*)", inside)
    if full:
        return full.group(1), full.group(2).strip(), False

    short = re.match(r"(\d{1,2})\s*(.*)", inside)
    pc_match = re.match(r"PC\s*(\d{1,2})", file_path.name, re.IGNORECASE)
    student_number = short.group(1) if short else (pc_match.group(1) if pc_match else "")
    name = short.group(2).strip() if short else inside
    prefix = class_prefix_from_folder(file_path.parent)
    if prefix and student_number:
        return prefix + student_number.zfill(2), name, True
    return "", name, False


def parse_nodes(code: str) -> list[ast.AST]:
    try:
        return list(ast.parse(code).body)
    except SyntaxError:
        pass
    nodes: list[ast.AST] = []
    for line in code.splitlines():
        try:
            tree = ast.parse(line)
        except SyntaxError:
            continue
        nodes.extend(tree.body)
    return nodes


def all_nodes(nodes: list[ast.AST], kind: type[ast.AST]) -> list[ast.AST]:
    return [child for node in nodes for child in ast.walk(node) if isinstance(child, kind)]


def assignments(nodes: list[ast.AST], target: str) -> list[ast.Assign]:
    return [
        node for node in nodes if isinstance(node, ast.Assign)
        and any(isinstance(item, ast.Name) and item.id == target for item in node.targets)
    ]


def is_name(node: ast.AST, name: str) -> bool:
    return isinstance(node, ast.Name) and node.id == name


def is_number(node: ast.AST, value: int | float) -> bool:
    return isinstance(node, ast.Constant) and node.value == value


def call_is(node: ast.AST, name: str, arg_name: str | None = None) -> bool:
    if not isinstance(node, ast.Call) or not is_name(node.func, name):
        return False
    return arg_name is None or (bool(node.args) and is_name(node.args[0], arg_name))


def const_string(node: ast.AST) -> str | None:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else None


def print_calls(nodes: list[ast.AST]) -> list[ast.Call]:
    return [
        call for call in all_nodes(nodes, ast.Call)
        if isinstance(call.func, ast.Name) and call.func.id == "print"
    ]


def result(label: str, ok: bool, reason_ok: str, reason_bad: str, points: int = 1) -> CriterionResult:
    integer_points = int(points)
    return CriterionResult(
        label, integer_points if ok else 0, integer_points, reason_ok if ok else reason_bad,
    )


def grade_canonical(canonical: int, block: str) -> list[CriterionResult]:
    code = active_code(block)
    nodes = parse_nodes(code)

    if canonical == 1:
        ok = any(
            isinstance(call.func, ast.Attribute) and call.func.attr == "format"
            and any(is_name(arg, "fahrenheit") for arg in call.args)
            for call in all_nodes(nodes, ast.Call)
        )
        return [result("format() 이용", ok, "format(fahrenheit) 사용", "format()과 fahrenheit 변수를 함께 사용하지 않음")]

    if canonical == 2:
        ok = any(call_is(assign.value, "int", "temp_float") for assign in assignments(nodes, "temp"))
        return [result("정수 형변환", ok, "temp = int(temp_float)", "temp_float를 int()로 변환해 temp에 저장하지 않음")]

    if canonical == 3:
        population_assign = False
        for assign in assignments(nodes, "population"):
            value = assign.value
            population_assign |= is_number(value, 51000000) or (
                call_is(value, "int") and bool(value.args) and is_number(value.args[0], 51000000)
            )
        joined = all_nodes(nodes, ast.JoinedStr)
        fstring_population = any(
            any(isinstance(child, ast.FormattedValue) and is_name(child.value, "population") for child in ast.walk(item))
            for item in joined
        )
        comma = any(
            isinstance(child, ast.FormattedValue) and is_name(child.value, "population")
            and isinstance(child.format_spec, ast.JoinedStr)
            and "," in "".join(const_string(v) or "" for v in child.format_spec.values)
            for item in joined for child in ast.walk(item)
        )
        return [
            result("population 정수값", population_assign, "population에 51000000 정수 저장", "population에 지정 정수값을 저장하지 않음"),
            result("f-string 활용", fstring_population, "f-string에서 population 사용", "f-string에서 population 변수를 사용하지 않음"),
            result("천 단위 쉼표", comma, "population에 , 서식 적용", "천 단위 쉼표 서식을 적용하지 않음"),
        ]

    if canonical == 4:
        percent_nodes = [node for node in all_nodes(nodes, ast.BinOp) if isinstance(node.op, ast.Mod)]
        percent_use = any(
            isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)
            and any(is_name(child, "earth_radius") for child in ast.walk(node.right))
            for node in percent_nodes
        )
        one_decimal = any(
            isinstance(node.left, ast.Constant) and isinstance(node.left.value, str)
            and re.search(r"%[^%]*\.1f", node.left.value)
            for node in percent_nodes
        ) or any(
            isinstance(child, ast.FormattedValue) and isinstance(child.format_spec, ast.JoinedStr)
            and ".1f" in "".join(const_string(v) or "" for v in child.format_spec.values)
            for item in all_nodes(nodes, ast.JoinedStr) for child in ast.walk(item)
        )
        return [
            result("서식지정자 이용", percent_use, "% 서식에 earth_radius 사용", "% 서식에 earth_radius를 사용하지 않음"),
            result("소수 이하 1자리", one_decimal, ".1f 설정", "소수점 첫째 자리 서식이 없음"),
        ]

    if canonical == 5:
        ok = False
        for call in print_calls(nodes):
            names = [arg.id for arg in call.args if isinstance(arg, ast.Name)]
            sep = next((const_string(item.value) for item in call.keywords if item.arg == "sep"), None)
            ok |= "first" in names and "last" in names and sep == " ♥ "
        return [result("print sep", ok, "first, last와 sep=' ♥ ' 사용", "지정 변수와 sep=' ♥ '를 함께 사용하지 않음")]

    if canonical == 6:
        floor = any(
            isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv)
            and is_name(node.left, "days") and is_number(node.right, 7)
            for node in all_nodes(nodes, ast.BinOp)
        )
        mod = any(
            isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod)
            and is_name(node.left, "days") and is_number(node.right, 7)
            for node in all_nodes(nodes, ast.BinOp)
        )
        return [result("몫·나머지 연산", floor and mod, "days // 7과 days % 7 사용", "몫과 나머지 연산 또는 days 변수 사용이 빠짐")]

    if canonical == 7:
        ok = any(
            any(const_string(arg) == "고등학교 1학년" for arg in call.args)
            and any(item.arg == "end" and const_string(item.value) == " " for item in call.keywords)
            for call in print_calls(nodes)
        )
        return [result("print end", ok, "end=' ' 사용", "첫 print문에서 end=' '를 사용하지 않음")]

    if canonical == 8:
        ok = any(
            isinstance(assign.value, ast.BinOp) and isinstance(assign.value.op, ast.Sub)
            and is_name(assign.value.left, "this_year") and call_is(assign.value.right, "int", "birth_str")
            for assign in assignments(nodes, "age")
        )
        return [result("형변환하여 나이 계산", ok, "this_year - int(birth_str)", "지정 변수와 int()를 이용한 뺄셈이 아님")]

    if canonical == 9:
        ok = False
        for assign in assignments(nodes, "free_shipping"):
            value = assign.value
            if not isinstance(value, ast.BoolOp) or not isinstance(value.op, ast.Or):
                continue
            has_amount = any(
                isinstance(node, ast.Compare) and (
                    (is_name(node.left, "total_amount") and any(is_number(item, 30000) for item in node.comparators))
                    or (is_number(node.left, 30000) and any(is_name(item, "total_amount") for item in node.comparators))
                ) for node in ast.walk(value)
            )
            has_premium = any(is_name(node, "is_premium") for node in ast.walk(value))
            ok |= has_amount and has_premium
        return [result("비교·논리 연산", ok, "구매액 비교와 is_premium을 or로 연결", "비교식과 is_premium을 or로 연결하지 않음")]

    if canonical == 10:
        ok = False
        for assign in assignments(nodes, "complete_title"):
            value = assign.value
            multiplications = [node for node in ast.walk(value) if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult)]
            decoration_count = sum(
                1 for node in multiplications
                if (is_name(node.left, "decoration") and is_number(node.right, 5))
                or (is_number(node.left, 5) and is_name(node.right, "decoration"))
            )
            ok |= decoration_count >= 2 and any(is_name(node, "title") for node in ast.walk(value))
        return [result("문자열 연산", ok, "decoration * 5와 title 변수 사용", "지정 변수와 문자열 반복·연결 연산을 사용하지 않음")]

    return []


def compact_code(text: str) -> str:
    return re.sub(r"\s+", "", active_code(text))


def active_code_with_indentation(block: str) -> str:
    """Return active source while retaining line positions and indentation."""
    lines: list[str] = []
    for line in block.splitlines():
        if line.lstrip().startswith("#"):
            restored = commented_code_candidate(line)
            lines.append(restored.rstrip() if restored is not None else "")
            continue
        code = split_code_comment(line).rstrip()
        if not code.strip() or "[문제" in code:
            lines.append("")
        else:
            lines.append(code)
    return "\n".join(lines)


class _ExpressionNormalizer(ast.NodeTransformer):
    """Normalize harmless operand order changes in commutative arithmetic."""

    def visit_Name(self, node: ast.Name) -> ast.AST:
        return ast.copy_location(ast.Name(id=node.id, ctx=ast.Load()), node)

    def visit_Attribute(self, node: ast.Attribute) -> ast.AST:
        node = self.generic_visit(node)
        node.ctx = ast.Load()
        return node

    def visit_Subscript(self, node: ast.Subscript) -> ast.AST:
        node = self.generic_visit(node)
        node.ctx = ast.Load()
        return node

    def visit_BinOp(self, node: ast.BinOp) -> ast.AST:
        node = self.generic_visit(node)
        if not isinstance(node.op, (ast.Add, ast.Mult)):
            return node
        operator_type = type(node.op)

        def flatten(value: ast.AST) -> list[ast.AST]:
            if isinstance(value, ast.BinOp) and isinstance(value.op, operator_type):
                return flatten(value.left) + flatten(value.right)
            return [value]

        operands = flatten(node)
        operands.sort(key=lambda value: ast.dump(value, include_attributes=False))
        rebuilt = operands[0]
        for operand in operands[1:]:
            rebuilt = ast.BinOp(left=rebuilt, op=operator_type(), right=operand)
        return ast.copy_location(rebuilt, node)


def canonical_ast(node: ast.AST) -> str:
    normalized = _ExpressionNormalizer().visit(copy.deepcopy(node))
    ast.fix_missing_locations(normalized)
    return ast.dump(normalized, include_attributes=False)


def assignment_signature(node: ast.AST) -> tuple | None:
    if isinstance(node, ast.AugAssign):
        target = copy.deepcopy(node.target)
        value = ast.BinOp(left=copy.deepcopy(node.target), op=copy.deepcopy(node.op), right=node.value)
    elif isinstance(node, ast.Assign) and len(node.targets) == 1:
        target = node.targets[0]
        value = node.value
    else:
        return None
    return "assign", canonical_ast(target), canonical_ast(value)


def statement_signature(node: ast.AST) -> tuple:
    assignment = assignment_signature(node)
    if assignment is not None:
        return assignment
    if isinstance(node, (ast.For, ast.AsyncFor)):
        return "for", canonical_ast(node.target), canonical_ast(node.iter)
    if isinstance(node, ast.While):
        return "while", canonical_ast(node.test)
    if isinstance(node, ast.If):
        return "if", canonical_ast(node.test)
    if isinstance(node, ast.Expr):
        return "expr", canonical_ast(node.value)
    if isinstance(node, ast.Break):
        return "break",
    if isinstance(node, ast.Continue):
        return "continue",
    if isinstance(node, ast.Pass):
        return "pass",
    return "node", canonical_ast(node)


def code_statement_signature(code: str) -> tuple | None:
    stripped = code.strip()
    if not stripped:
        return None
    if re.match(r"^elif\b", stripped):
        header = re.sub(r"^elif\b", "if", stripped, count=1)
        try:
            node = ast.parse(header + "\n    pass").body[0]
            return "elif", canonical_ast(node.test)
        except (SyntaxError, AttributeError):
            return None
    if re.fullmatch(r"else\s*:", stripped):
        return "else",
    try:
        tree = ast.parse(stripped)
    except SyntaxError:
        if not stripped.endswith(":"):
            return None
        try:
            tree = ast.parse(stripped + "\n    pass")
        except SyntaxError:
            return None
    if len(tree.body) != 1:
        return None
    return statement_signature(tree.body[0])


def statement_candidates(block: str) -> list[tuple[tuple, int]]:
    source = active_code_with_indentation(block)
    lines = source.splitlines()
    candidates: list[tuple[tuple, int]] = []

    # Parse the complete problem whenever possible, so nested statements are found.
    try:
        tree = ast.parse(source)
    except SyntaxError:
        tree = None
    if tree is not None:
        for node in ast.walk(tree):
            if not isinstance(node, ast.stmt) or not hasattr(node, "lineno"):
                continue
            line = lines[node.lineno - 1] if node.lineno <= len(lines) else ""
            candidates.append((statement_signature(node), leading_indent_width(line)))

    # An unfinished neighboring blank must not prevent an independently valid line
    # from being graded. Parse every source line as a second, tolerant pass.
    for line in lines:
        if not line.strip():
            continue
        signature = code_statement_signature(line)
        if signature is not None:
            candidates.append((signature, leading_indent_width(line)))
    return candidates


def alternative_matches(block: str, alternative: str, reference_indent: int = 0) -> bool:
    """Match code semantics, enforcing indentation only for an indented answer blank."""
    student_code = active_code_with_indentation(block)
    if not student_code or not alternative.strip():
        return False

    expected_signature = code_statement_signature(alternative)
    if expected_signature is not None:
        for student_signature, student_indent in statement_candidates(block):
            if student_signature != expected_signature:
                continue
            if reference_indent > 0 and student_indent != reference_indent:
                continue
            return True

    try:
        student_tree = ast.parse(student_code)
        answer_tree = ast.parse(alternative)
    except SyntaxError:
        normalized = re.sub(r"\s+", "", alternative)
        if not normalized:
            return False
        for line in active_code_with_indentation(block).splitlines():
            if normalized not in re.sub(r"\s+", "", line):
                continue
            if reference_indent > 0 and leading_indent_width(line) != reference_indent:
                continue
            return True
        return False

    student_nodes = {
        canonical_ast(node)
        for node in ast.walk(student_tree)
    }
    expected_nodes: list[ast.AST] = []
    for statement in answer_tree.body:
        if isinstance(statement, ast.Expr):
            expected_nodes.append(statement.value)
        else:
            expected_nodes.append(statement)
    return bool(expected_nodes) and all(
        canonical_ast(node) in student_nodes
        for node in expected_nodes
    )


def grade_with_rules(canonical: int, block: str, rules: dict[str, dict]) -> list[CriterionResult]:
    builtins = {item.label: item for item in grade_canonical(canonical, block)}
    graded: list[CriterionResult] = []
    for criterion in rules[str(canonical)]["criteria"]:
        label = str(criterion["label"])
        points = int(criterion["points"])
        builtin = builtins.get(str(criterion.get("builtin_label", "")))
        builtin_ok = bool(builtin and builtin.earned >= builtin.maximum)
        reference_answer = str(criterion.get("reference_answer", "")).strip()
        reference_indent = max(0, int(criterion.get("reference_indent", 0) or 0))
        reference_content_ok = bool(
            reference_answer and alternative_matches(block, reference_answer)
        )
        reference_ok = bool(
            reference_answer and alternative_matches(block, reference_answer, reference_indent)
        )
        matched_penalties = [
            penalty for penalty in criterion.get("penalty_answers", [])
            if alternative_matches(block, str(penalty.get("pattern", "")))
        ]
        matched_answer = next(
            (
                answer for answer in criterion.get("alternatives", [])
                if alternative_matches(block, answer, reference_indent)
            ),
            None,
        )
        alternative_content_ok = any(
            alternative_matches(block, answer)
            for answer in criterion.get("alternatives", [])
        )
        if matched_penalties:
            deduction = min(points, sum(int(item["deduction"]) for item in matched_penalties))
            earned = points - deduction
            descriptions = " / ".join(str(item["description"]) for item in matched_penalties)
            reason = f"감점답안 적용(-{deduction}점): {descriptions}"
        elif builtin_ok or reference_ok:
            earned = points
            reason = builtin.reason if builtin_ok and builtin else "정답지 기준 코드와 일치"
        elif matched_answer is not None:
            earned = points
            preview = " ".join(matched_answer.split())
            if len(preview) > 55:
                preview = preview[:52] + "..."
            reason = f"등록된 유사답안 인정: {preview}"
        elif reference_indent > 0 and (reference_content_ok or alternative_content_ok):
            earned = 0
            reason = f"답안 내용은 맞지만 들여쓰기 위치가 올바르지 않음(기준 {reference_indent}칸)"
        elif builtin:
            earned = 0
            reason = builtin.reason
        elif reference_answer:
            earned = 0
            reason = "정답지 기준 코드와 일치하지 않음"
        elif criterion.get("alternatives"):
            earned = 0
            reason = "등록된 유사답안과 일치하지 않음"
        else:
            earned = 0
            reason = "판정할 유사답안이 등록되지 않음"
        graded.append(CriterionResult(label, earned, points, reason))
    return graded


def grade_student_reference(
    path: str | Path, assessment: AssessmentSpec, rules: dict[str, dict],
    form_mappings: dict[str, dict[int, int]] | None = None,
) -> StudentResult:
    text = read_text(path)
    student_id, name, identity_repaired = identity_from_filename(path)
    sections = extract_question_units(text)
    exam_type = detect_type(path, text, extract_sections(text))
    form_mappings = form_mappings or {}
    if exam_type == "유형 미확인":
        exam_type = infer_type_from_mapping(sections, assessment, form_mappings)
    form_mapping = form_mappings.get(exam_type, {})
    questions: list[QuestionResult] = []
    notes: list[str] = []
    if identity_repaired:
        notes.append("파일명에서 학번 자동 보정")

    transcript = text.lstrip().startswith("Python ") or "========================================= RESTART:" in text
    for form_no in range(1, assessment.question_count + 1):
        block = sections.get(form_no, "")
        canonical = form_mapping.get(form_no)
        if canonical is None:
            canonical = match_reference_question(block, assessment, form_no) if block else (
                form_no if form_no in assessment.question_ids else assessment.question_ids[0]
            )
        if transcript:
            criteria = [CriterionResult(
                "소스 코드", 0, question_max(rules, canonical), "파이썬 소스가 아닌 실행 기록",
            )]
        elif not block:
            criteria = grade_with_rules(canonical, "", rules)
            for item in criteria:
                item.reason = "문항을 찾지 못함"
        else:
            criteria = grade_with_rules(canonical, block, rules)
            if not active_code(block):
                for item in criteria:
                    item.reason = "문항 전체가 미작성"
        questions.append(QuestionResult(form_no, canonical, criteria))

    if transcript:
        notes.append("소스가 아닌 IDLE 실행 기록이 제출됨")
    if exam_type == "유형 미확인":
        notes.append("A형·B형을 파일명에서 확인하지 못함")
    if len(sections) < assessment.question_count:
        notes.append(f"문항 표식 {len(sections)}/{assessment.question_count}개 확인")
    return StudentResult(Path(path).name, student_id, name, exam_type, questions, notes)


def grade_student(
    path: str | Path, rules: dict[str, dict] | None = None,
    assessment: AssessmentSpec | None = None,
    form_mappings: dict[str, dict[int, int]] | None = None,
) -> StudentResult:
    if assessment is not None and assessment.mode == "reference":
        normalized = normalize_rules(rules, assessment.default_rules) if rules is not None else load_rules(
            assessment.assessment_id, assessment.default_rules,
        )
        return grade_student_reference(path, assessment, normalized, form_mappings)
    rules = normalize_rules(rules) if rules is not None else load_rules()
    text = read_text(path)
    student_id, name, identity_repaired = identity_from_filename(path)
    if text.lstrip().startswith("Python ") or "========================================= RESTART:" in text:
        exam_type = detect_type(path, text, {})
        questions = [
            QuestionResult(form_no, FORM_TO_CANONICAL.get(exam_type, FORM_TO_CANONICAL["홀수형"])[form_no], [
                CriterionResult(
                    "소스 코드", 0,
                    question_max(rules, FORM_TO_CANONICAL.get(exam_type, FORM_TO_CANONICAL["홀수형"])[form_no]),
                    "파이썬 소스가 아닌 실행 기록",
                )
            ]) for form_no in range(1, 11)
        ]
        notes = ["소스가 아닌 IDLE 실행 기록이 제출됨"]
        if identity_repaired:
            notes.append("파일명에서 학번 자동 보정")
        return StudentResult(Path(path).name, student_id, name, exam_type, questions, notes)

    sections = extract_sections(text)
    exam_type = detect_type(path, text, sections)
    mapping = FORM_TO_CANONICAL.get(exam_type, FORM_TO_CANONICAL["홀수형"])
    questions = []
    notes = []
    if identity_repaired:
        notes.append("파일명에서 학번 자동 보정")
    for form_no in range(1, 11):
        block = sections.get(form_no, "")
        canonical = identify_canonical_question(block) or mapping[form_no]
        if not block:
            criteria = grade_with_rules(canonical, "", rules)
            for item in criteria:
                item.reason = "문항을 찾지 못함"
        else:
            criteria = grade_with_rules(canonical, block, rules)
            if not active_code(block):
                for item in criteria:
                    item.reason = "문항 전체가 주석 처리되었거나 미작성"
        questions.append(QuestionResult(form_no, canonical, criteria))
    if exam_type == "유형 미확인":
        notes.append("홀수형·짝수형을 자동 확인하지 못해 홀수형 순서로 임시 채점")
    if len(sections) < 10:
        notes.append(f"문항 표식 {len(sections)}/10개 확인")
    return StudentResult(Path(path).name, student_id, name, exam_type, questions, notes)


def format_points(value: int) -> str:
    return str(int(value))


def export_xlsx(
    results: list[StudentResult], output_path: str | Path,
    rules: dict[str, dict] | None = None,
) -> None:
    rules = rules if rules is not None else load_rules()
    try:
        from openpyxl import Workbook
        from openpyxl.formatting.rule import CellIsRule, FormulaRule
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError("엑셀 저장 구성요소가 없습니다. 프로그램을 다시 설치해 주세요.") from exc

    workbook = Workbook()
    workbook.remove(workbook.active)
    preferred_types = {"A형": 0, "B형": 1, "홀수형": 2, "짝수형": 3, "유형 미확인": 9}
    exam_types = sorted(
        {student.exam_type for student in results},
        key=lambda value: (preferred_types.get(value, 8), value),
    )
    if not exam_types:
        exam_types = ["채점결과"]
    question_count = max((len(student.questions) for student in results), default=len(rules))
    visible_layouts: list[tuple[str, int]] = []

    for exam_type in exam_types:
        sheet = workbook.create_sheet(exam_type)
        members = sorted((row for row in results if row.exam_type == exam_type), key=lambda row: row.student_id)
        headers = ["학번", "이름", "파일명"]
        for number in range(1, question_count + 1):
            maximum = max(
                (
                    question.maximum for student in members for question in student.questions
                    if question.form_number == number
                ),
                default=0,
            )
            headers.append(f"{number}번\n({maximum}점)")
        headers += ["총점", "확인사항", "세부 판정"]
        sheet.append(headers)
        for student in members:
            scores = {question.form_number: question.earned for question in student.questions}
            failed_by_question = []
            for question in student.questions:
                failed_criteria = []
                for item in question.criteria:
                    if item.earned < item.maximum:
                        failed_criteria.append(f"{item.label}: {item.reason}")
                if failed_criteria:
                    failed_by_question.append(
                        f"{question.form_number}번 " + " / ".join(failed_criteria)
                    )
            details = "\n".join(failed_by_question)
            notes = "; ".join(student.notes)
            sheet.append([
                student.student_id, student.name, student.filename,
                *[int(scores.get(number, 0)) for number in range(1, question_count + 1)],
                student.total, notes, details,
            ])
            visible_lines = max(1, details.count("\n") + 1, notes.count("\n") + 1)
            sheet.row_dimensions[sheet.max_row].height = max(18, visible_lines * 16)

        sheet.freeze_panes = "D2"
        total_column = 3 + question_count + 1
        notes_column = total_column + 1
        details_column = total_column + 2
        last_column_letter = get_column_letter(details_column)
        total_column_letter = get_column_letter(total_column)
        sheet.auto_filter.ref = f"A1:{last_column_letter}{max(1, sheet.max_row)}"
        sheet.sheet_view.showGridLines = False
        dark = PatternFill("solid", fgColor="1F4E78")
        for cell in sheet[1]:
            cell.fill = dark
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sheet.row_dimensions[1].height = 34
        widths = [12, 12, 38] + [10] * question_count + [10, 28, 75]
        for index, width in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=cell.column >= notes_column)
        if sheet.max_row >= 2:
            maximum_total = max((sum(question.maximum for question in member.questions) for member in members), default=0)
            sheet.conditional_formatting.add(
                f"{total_column_letter}2:{total_column_letter}{sheet.max_row}",
                CellIsRule(
                    operator="lessThan", formula=[str(maximum_total)],
                    fill=PatternFill("solid", fgColor="FFF2CC"),
                ),
            )
        visible_layouts.append((exam_type, details_column))

    # Keep an invisible snapshot of the exported values. Conditional formatting on
    # the two visible sheets compares each cell with this snapshot, so later manual
    # edits are immediately marked without macros.
    for exam_type, last_column in visible_layouts:
        sheet = workbook[exam_type]
        baseline_name = f"_원본_{exam_type}"
        baseline = workbook.create_sheet(baseline_name)
        for row in range(1, 501):
            for column in range(1, last_column + 1):
                baseline.cell(row=row, column=column, value=sheet.cell(row=row, column=column).value)
        baseline.sheet_state = "veryHidden"
        original_ref = f'INDIRECT("\'{baseline_name}\'!"&ADDRESS(ROW(),COLUMN(),4))'
        changed_formula = f'NOT(EXACT(A1&"",{original_ref}&""))'
        sheet.conditional_formatting.add(
            f"A1:{get_column_letter(last_column)}500",
            FormulaRule(
                formula=[changed_formula],
                font=Font(color="FFFF0000", bold=True),
                fill=PatternFill("solid", fgColor="FFFFC7CE"),
            ),
        )
    workbook.calculation.calcMode = "auto"
    workbook.calculation.fullCalcOnLoad = True
    workbook.calculation.forceFullCalc = True
    workbook.save(output_path)


class CriterionDialog(tk.Toplevel):
    def __init__(self, parent, title: str, label: str = "", points: int = 1):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result: tuple[str, int] | None = None
        self.label_var = tk.StringVar(value=label)
        self.points_var = tk.StringVar(value=str(int(points)))

        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="채점기준").grid(row=0, column=0, sticky="w", pady=5)
        label_entry = ttk.Entry(body, textvariable=self.label_var, width=46)
        label_entry.grid(row=0, column=1, sticky="ew", pady=5)
        ttk.Label(body, text="배점").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Entry(body, textvariable=self.points_var, width=12).grid(row=1, column=1, sticky="w", pady=5)
        buttons = ttk.Frame(body)
        buttons.grid(row=2, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="취소", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="확인", command=self._accept).pack(side="right", padx=6)
        body.columnconfigure(1, weight=1)
        label_entry.focus_set()
        self.bind("<Return>", lambda _event: self._accept())
        self.bind("<Escape>", lambda _event: self.destroy())

    def _accept(self):
        label = self.label_var.get().strip()
        try:
            points = int(self.points_var.get())
        except ValueError:
            messagebox.showwarning("배점 확인", "배점은 정수로 입력해 주세요.", parent=self)
            return
        if not label:
            messagebox.showwarning("채점기준 확인", "채점기준을 입력해 주세요.", parent=self)
            return
        if points <= 0:
            messagebox.showwarning("배점 확인", "배점은 0보다 커야 합니다.", parent=self)
            return
        self.result = (label, points)
        self.destroy()


class AlternativeDialog(tk.Toplevel):
    def __init__(self, parent, value: str = "", answer_kind: str = "유사답안"):
        super().__init__(parent)
        self.answer_kind = answer_kind
        self.title(f"{answer_kind} 입력")
        self.geometry("680x360")
        self.minsize(520, 280)
        self.transient(parent)
        self.grab_set()
        self.result: str | None = None

        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(
            body,
            text=(
                "이 채점기준에서 정답으로 인정할 코드 한 가지를 입력하세요."
                if answer_kind == "유사답안"
                else "이 채점기준에서 오답으로 처리할 코드 한 가지를 입력하세요."
            ) + f"\n여러 줄 코드도 입력할 수 있으며, {answer_kind}은 하나씩 여러 개 등록할 수 있습니다.",
        ).pack(anchor="w", pady=(0, 8))
        self.text = tk.Text(body, wrap="none", undo=True, font=("Consolas", 11), height=10)
        self.text.pack(fill="both", expand=True)
        self.text.insert("1.0", value)
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(10, 0))
        ttk.Button(buttons, text="취소", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="저장", command=self._accept).pack(side="right", padx=6)
        self.text.focus_set()
        self.bind("<Escape>", lambda _event: self.destroy())

    def _accept(self):
        value = self.text.get("1.0", "end-1c").strip()
        if not value:
            messagebox.showwarning(
                f"{self.answer_kind} 확인", f"{self.answer_kind} 코드를 입력해 주세요.", parent=self,
            )
            return
        self.result = value
        self.destroy()


class PenaltyDialog(tk.Toplevel):
    def __init__(self, parent, value: dict | None = None):
        super().__init__(parent)
        value = value or {}
        self.title("감점답안 입력")
        self.geometry("720x570")
        self.minsize(580, 480)
        self.transient(parent)
        self.grab_set()
        self.result: dict | None = None
        self.deduction_var = tk.StringVar(value=str(int(value.get("deduction", 1))))

        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(
            body,
            text="감점할 답안의 코드 형태와 세부 판정에 표시할 사유를 입력하세요.",
        ).pack(anchor="w", pady=(0, 8))

        ttk.Label(body, text="감점답안 코드 또는 답안 형태 (자동 판정에 사용)").pack(anchor="w")
        self.pattern_text = tk.Text(body, wrap="none", undo=True, font=("Consolas", 11), height=8)
        self.pattern_text.pack(fill="both", expand=True, pady=(3, 10))
        self.pattern_text.insert("1.0", str(value.get("pattern", "")))

        ttk.Label(body, text="감점 사유 (서술형, 엑셀 세부 판정에 표시)").pack(anchor="w")
        self.description_text = tk.Text(body, wrap="word", undo=True, height=4)
        self.description_text.pack(fill="x", pady=(3, 10))
        self.description_text.insert("1.0", str(value.get("description", "")))

        points_row = ttk.Frame(body)
        points_row.pack(fill="x")
        ttk.Label(points_row, text="감점 점수 (정수)").pack(side="left")
        ttk.Entry(points_row, textvariable=self.deduction_var, width=10).pack(side="left", padx=8)

        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(12, 0))
        ttk.Button(buttons, text="취소", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="저장", command=self._accept).pack(side="right", padx=6)
        self.pattern_text.focus_set()
        self.bind("<Escape>", lambda _event: self.destroy())

    def _accept(self):
        pattern = self.pattern_text.get("1.0", "end-1c").strip()
        description = self.description_text.get("1.0", "end-1c").strip()
        try:
            deduction = int(self.deduction_var.get())
        except ValueError:
            messagebox.showwarning("감점 점수 확인", "감점 점수는 정수로 입력해 주세요.", parent=self)
            return
        if not pattern:
            messagebox.showwarning("감점답안 확인", "자동으로 찾을 감점답안 형태를 입력해 주세요.", parent=self)
            return
        if not description:
            messagebox.showwarning("감점 사유 확인", "엑셀에 표시할 감점 사유를 서술해 주세요.", parent=self)
            return
        if deduction <= 0:
            messagebox.showwarning("감점 점수 확인", "감점 점수는 1 이상의 정수여야 합니다.", parent=self)
            return
        self.result = {
            "pattern": pattern,
            "description": description,
            "deduction": deduction,
        }
        self.destroy()


class RulesEditor(tk.Toplevel):
    def __init__(self, app: "GraderApp"):
        super().__init__(app)
        self.app = app
        self.rules = copy.deepcopy(app.rules)
        self.question_ids = list(app.question_ids)
        self.current_number: int | None = None
        self.problem_var = tk.StringVar()
        self.title("문제별 배점기준·유사답안·감점답안 설정")
        self.geometry("1180x680")
        self.minsize(980, 560)
        self.transient(app)
        self.grab_set()
        self._build()
        self.problem_list.selection_set(0)
        self._select_problem()

    def _build(self):
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)
        ttk.Label(
            outer,
            text="문제를 선택한 뒤 채점기준을 만들고, 기준마다 유사답안과 감점답안을 여러 개 등록할 수 있습니다.",
        ).pack(anchor="w", pady=(0, 10))

        panes = ttk.Panedwindow(outer, orient="horizontal")
        panes.pack(fill="both", expand=True)

        problem_frame = ttk.LabelFrame(panes, text="문제 (문제번호가 아닌 내용으로 선택)", padding=8)
        criterion_frame = ttk.LabelFrame(panes, text="문제별 배점기준", padding=8)
        answer_frame = ttk.LabelFrame(panes, text="선택한 기준의 답안 판정", padding=8)
        panes.add(problem_frame, weight=3)
        panes.add(criterion_frame, weight=4)
        panes.add(answer_frame, weight=5)

        self.problem_list = tk.Listbox(problem_frame, exportselection=False, activestyle="none")
        self.problem_list.pack(fill="both", expand=True)
        self.problem_list.bind("<<ListboxSelect>>", lambda _event: self._select_problem())
        ttk.Label(problem_frame, text="문제 설명").pack(anchor="w", pady=(10, 3))
        ttk.Entry(problem_frame, textvariable=self.problem_var).pack(fill="x")
        ttk.Button(problem_frame, text="문제 설명 적용", command=self._apply_problem_name).pack(fill="x", pady=(6, 0))
        self._refresh_problem_list()

        self.criteria_tree = ttk.Treeview(
            criterion_frame, columns=("label", "points"), show="headings", selectmode="browse",
        )
        self.criteria_tree.heading("label", text="채점기준")
        self.criteria_tree.heading("points", text="배점")
        self.criteria_tree.column("label", width=225, anchor="w")
        self.criteria_tree.column("points", width=55, anchor="center", stretch=False)
        self.criteria_tree.pack(fill="both", expand=True)
        self.criteria_tree.bind("<<TreeviewSelect>>", lambda _event: self._refresh_answer_lists())
        self.criteria_tree.bind("<Double-1>", lambda _event: self._edit_criterion())
        criterion_buttons = ttk.Frame(criterion_frame)
        criterion_buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(criterion_buttons, text="기준 추가", command=self._add_criterion).pack(side="left")
        ttk.Button(criterion_buttons, text="수정", command=self._edit_criterion).pack(side="left", padx=4)
        ttk.Button(criterion_buttons, text="삭제", command=self._delete_criterion).pack(side="left")

        ttk.Label(
            answer_frame,
            text="감점답안이 먼저 적용됩니다. 감점답안이 아니면 유사답안 또는 기본 자동 판정으로 채점합니다.",
        ).pack(anchor="w", pady=(0, 7))

        answer_tabs = ttk.Notebook(answer_frame)
        answer_tabs.pack(fill="both", expand=True)
        accepted_tab = ttk.Frame(answer_tabs, padding=8)
        penalty_tab = ttk.Frame(answer_tabs, padding=8)
        answer_tabs.add(accepted_tab, text="유사답안 (정답 인정)")
        answer_tabs.add(penalty_tab, text="감점답안 (부분점수)")

        self.answer_list = tk.Listbox(accepted_tab, exportselection=False, activestyle="none")
        self.answer_list.pack(fill="both", expand=True)
        self.answer_list.bind("<Double-1>", lambda _event: self._edit_alternative())
        answer_buttons = ttk.Frame(accepted_tab)
        answer_buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(answer_buttons, text="유사답안 추가", command=self._add_alternative).pack(side="left")
        ttk.Button(answer_buttons, text="수정", command=self._edit_alternative).pack(side="left", padx=4)
        ttk.Button(answer_buttons, text="삭제", command=self._delete_alternative).pack(side="left")

        self.penalty_list = tk.Listbox(penalty_tab, exportselection=False, activestyle="none")
        self.penalty_list.pack(fill="both", expand=True)
        self.penalty_list.bind("<Double-1>", lambda _event: self._edit_penalty_answer())
        penalty_buttons = ttk.Frame(penalty_tab)
        penalty_buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(penalty_buttons, text="감점답안 추가", command=self._add_penalty_answer).pack(side="left")
        ttk.Button(penalty_buttons, text="수정", command=self._edit_penalty_answer).pack(side="left", padx=4)
        ttk.Button(penalty_buttons, text="삭제", command=self._delete_penalty_answer).pack(side="left")

        bottom = ttk.Frame(outer)
        bottom.pack(fill="x", pady=(10, 0))
        ttk.Button(bottom, text="전체 기본값 복원", command=self._reset_defaults).pack(side="left")
        ttk.Button(bottom, text="취소", command=self.destroy).pack(side="right")
        ttk.Button(bottom, text="설정 저장", command=self._save).pack(side="right", padx=6)

    def _refresh_problem_list(self):
        selected = self.problem_list.curselection() if hasattr(self, "problem_list") else ()
        self.problem_list.delete(0, "end")
        for number in self.question_ids:
            self.problem_list.insert("end", self.rules[str(number)]["problem"])
        if selected:
            self.problem_list.selection_set(selected[0])

    def _select_problem(self):
        selected = self.problem_list.curselection()
        if not selected:
            return
        self.current_number = self.question_ids[selected[0]]
        self.problem_var.set(self.rules[str(self.current_number)]["problem"])
        self._refresh_criteria()

    def _apply_problem_name(self):
        if self.current_number is None:
            return
        value = self.problem_var.get().strip()
        if not value:
            messagebox.showwarning("문제 설명 확인", "문제 설명을 입력해 주세요.", parent=self)
            return
        self.rules[str(self.current_number)]["problem"] = value
        index = self.question_ids.index(self.current_number)
        self.problem_list.delete(index)
        self.problem_list.insert(index, value)
        self.problem_list.selection_set(index)

    def _current_criteria(self) -> list[dict]:
        if self.current_number is None:
            return []
        return self.rules[str(self.current_number)]["criteria"]

    def _selected_criterion(self) -> dict | None:
        selected = self.criteria_tree.selection()
        if not selected:
            return None
        criterion_id = selected[0]
        return next((item for item in self._current_criteria() if item["id"] == criterion_id), None)

    def _refresh_criteria(self, select_id: str | None = None):
        self.criteria_tree.delete(*self.criteria_tree.get_children())
        for item in self._current_criteria():
            self.criteria_tree.insert(
                "", "end", iid=item["id"],
                values=(item["label"], int(item["points"])),
            )
        children = self.criteria_tree.get_children()
        target = select_id if select_id in children else (children[0] if children else None)
        if target:
            self.criteria_tree.selection_set(target)
        self._refresh_answer_lists()

    def _add_criterion(self):
        dialog = CriterionDialog(self, "채점기준 추가")
        self.wait_window(dialog)
        if not dialog.result:
            return
        label, points = dialog.result
        item = {
            "id": f"custom-{uuid.uuid4().hex}", "label": label, "points": points,
            "builtin_label": "", "alternatives": [], "penalty_answers": [],
        }
        self._current_criteria().append(item)
        self._refresh_criteria(item["id"])

    def _edit_criterion(self):
        item = self._selected_criterion()
        if not item:
            return
        dialog = CriterionDialog(self, "채점기준 수정", item["label"], item["points"])
        self.wait_window(dialog)
        if not dialog.result:
            return
        item["label"], item["points"] = dialog.result
        self._refresh_criteria(item["id"])

    def _delete_criterion(self):
        item = self._selected_criterion()
        if not item:
            return
        if len(self._current_criteria()) <= 1:
            messagebox.showwarning("삭제할 수 없음", "문제마다 채점기준이 한 개 이상 있어야 합니다.", parent=self)
            return
        if not messagebox.askyesno(
            "채점기준 삭제", f"'{item['label']}' 기준과 등록된 모든 답안을 삭제할까요?", parent=self,
        ):
            return
        self._current_criteria().remove(item)
        self._refresh_criteria()

    def _refresh_alternatives(self):
        self.answer_list.delete(0, "end")
        item = self._selected_criterion()
        if not item:
            return
        for index, answer in enumerate(item.get("alternatives", []), 1):
            preview = " ⏎ ".join(answer.splitlines())
            self.answer_list.insert("end", f"{index}. {preview}")

    def _refresh_penalty_answers(self):
        self.penalty_list.delete(0, "end")
        item = self._selected_criterion()
        if not item:
            return
        for index, penalty in enumerate(item.get("penalty_answers", []), 1):
            pattern = " ⏎ ".join(str(penalty["pattern"]).splitlines())
            description = " ".join(str(penalty["description"]).splitlines())
            self.penalty_list.insert(
                "end", f"{index}. -{int(penalty['deduction'])}점 | {description} | {pattern}",
            )

    def _refresh_answer_lists(self):
        self._refresh_alternatives()
        self._refresh_penalty_answers()

    def _add_alternative(self):
        item = self._selected_criterion()
        if not item:
            messagebox.showwarning("채점기준 선택", "유사답안을 넣을 채점기준을 먼저 선택하세요.", parent=self)
            return
        dialog = AlternativeDialog(self)
        self.wait_window(dialog)
        if dialog.result:
            item.setdefault("alternatives", []).append(dialog.result)
            self._refresh_alternatives()
            self.answer_list.selection_set("end")

    def _edit_alternative(self):
        item = self._selected_criterion()
        selected = self.answer_list.curselection()
        if not item or not selected:
            return
        index = selected[0]
        dialog = AlternativeDialog(self, item["alternatives"][index])
        self.wait_window(dialog)
        if dialog.result:
            item["alternatives"][index] = dialog.result
            self._refresh_alternatives()
            self.answer_list.selection_set(index)

    def _delete_alternative(self):
        item = self._selected_criterion()
        selected = self.answer_list.curselection()
        if not item or not selected:
            return
        index = selected[0]
        if messagebox.askyesno("유사답안 삭제", "선택한 유사답안을 삭제할까요?", parent=self):
            del item["alternatives"][index]
            self._refresh_alternatives()

    def _add_penalty_answer(self):
        item = self._selected_criterion()
        if not item:
            messagebox.showwarning("채점기준 선택", "감점답안을 넣을 채점기준을 먼저 선택하세요.", parent=self)
            return
        dialog = PenaltyDialog(self)
        self.wait_window(dialog)
        if dialog.result:
            item.setdefault("penalty_answers", []).append(dialog.result)
            self._refresh_penalty_answers()
            self.penalty_list.selection_set("end")

    def _edit_penalty_answer(self):
        item = self._selected_criterion()
        selected = self.penalty_list.curselection()
        if not item or not selected:
            return
        index = selected[0]
        dialog = PenaltyDialog(self, item["penalty_answers"][index])
        self.wait_window(dialog)
        if dialog.result:
            item["penalty_answers"][index] = dialog.result
            self._refresh_penalty_answers()
            self.penalty_list.selection_set(index)

    def _delete_penalty_answer(self):
        item = self._selected_criterion()
        selected = self.penalty_list.curselection()
        if not item or not selected:
            return
        index = selected[0]
        if messagebox.askyesno("감점답안 삭제", "선택한 감점답안을 삭제할까요?", parent=self):
            del item["penalty_answers"][index]
            self._refresh_penalty_answers()

    def _reset_defaults(self):
        if not messagebox.askyesno(
            "전체 기본값 복원", "모든 배점기준, 유사답안, 감점답안을 처음 상태로 되돌릴까요?", parent=self,
        ):
            return
        self.rules = copy.deepcopy(self.app.default_rules)
        self.current_number = None
        self._refresh_problem_list()
        self.problem_list.selection_clear(0, "end")
        self.problem_list.selection_set(0)
        self._select_problem()

    def _save(self):
        self._apply_problem_name()
        self.rules = normalize_rules(self.rules, self.app.default_rules)
        try:
            save_rules(
                self.rules, self.app.assessment_id, self.app.default_rules,
            )
        except OSError as exc:
            messagebox.showerror("설정 저장 실패", str(exc), parent=self)
            return
        self.app.rules = copy.deepcopy(self.rules)
        self.app.status.set(
            f"배점기준·유사답안·감점답안 설정 저장 완료 (총 {total_max(self.rules)}점)"
        )
        self.destroy()


class GraderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("파이썬 수행평가 실전 채점기")
        self.geometry("1160x720")
        self.minsize(900, 560)
        self.answer_path = tk.StringVar()
        self.paper_path = tk.StringVar()
        self.students_dir = tk.StringVar()
        self.status = tk.StringVar(value="정답 파일과 시험지 하나를 선택하세요.")
        self.assessment: AssessmentSpec | None = None
        self.assessment_id = "legacy"
        self.default_rules = make_default_rules()
        self.question_ids = list(range(1, 11))
        self.rules = load_rules("legacy", self.default_rules)
        self.results: list[StudentResult] = []
        self._build()

    def _build(self):
        frame = ttk.Frame(self, padding=12)
        frame.pack(fill="both", expand=True)
        files = ttk.LabelFrame(frame, text="기준 파일", padding=10)
        files.pack(fill="x")
        self._file_row(files, 0, "정답 파일", self.answer_path)
        self._file_row(files, 1, "시험지", self.paper_path)
        ttk.Label(files, text="학생 답안 폴더", width=13).grid(row=2, column=0, padx=4, pady=4)
        ttk.Entry(files, textvariable=self.students_dir).grid(row=2, column=1, padx=4, pady=4, sticky="ew")
        ttk.Button(files, text="폴더 선택", command=self.choose_folder).grid(row=2, column=2, padx=4, pady=4)
        files.columnconfigure(1, weight=1)

        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=10)
        ttk.Button(actions, text="폴더의 학생 답안 채점", command=self.choose_students).pack(side="left")
        ttk.Button(actions, text="엑셀 저장", command=self.save).pack(side="left", padx=8)
        ttk.Button(
            actions, text="배점기준·유사답안·감점답안 설정", command=self.open_rules_editor,
        ).pack(side="left")
        ttk.Label(actions, textvariable=self.status).pack(side="right")

        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tree_frame, show="headings")
        x_scroll = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.tree.xview)
        y_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(xscrollcommand=x_scroll.set, yscrollcommand=y_scroll.set)
        self._configure_tree(len(self.question_ids))
        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)

    def _configure_tree(self, question_count: int):
        keys = ("id", "name", "type", *[f"q{i}" for i in range(1, question_count + 1)], "total", "note")
        self.tree.configure(columns=keys)
        columns = [("id", "학번", 80), ("name", "이름", 80), ("type", "유형", 65)]
        columns += [(f"q{i}", f"{i}번", 48) for i in range(1, question_count + 1)]
        columns += [("total", "총점", 60), ("note", "확인사항", 270)]
        for key, label, width in columns:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, anchor="center" if key != "note" else "w")

    def prepare_assessment(self) -> bool:
        if not self.answer_path.get() or not self.paper_path.get():
            messagebox.showwarning("기준 파일 필요", "정답 파일과 시험지 하나를 먼저 선택하세요.")
            return False
        try:
            assessment = build_assessment_spec(self.answer_path.get(), self.paper_path.get())
        except Exception as exc:
            messagebox.showerror("기준 파일 분석 실패", str(exc))
            return False
        storage_id = "legacy" if assessment.mode == "legacy" else assessment.assessment_id
        changed = self.assessment is None or storage_id != self.assessment_id
        self.assessment = assessment
        self.assessment_id = storage_id
        self.default_rules = copy.deepcopy(assessment.default_rules)
        self.question_ids = list(assessment.question_ids)
        if changed:
            self.rules = load_rules(storage_id, self.default_rules)
            self.results = []
            self.tree.delete(*self.tree.get_children())
        self._configure_tree(assessment.question_count)
        self.status.set(
            f"기준 파일 분석 완료: {assessment.question_count}문항, 총 {total_max(self.rules)}점"
        )
        return True

    def open_rules_editor(self):
        if self.prepare_assessment():
            RulesEditor(self)

    @staticmethod
    def _file_row(parent, row, label, variable):
        ttk.Label(parent, text=label, width=13).grid(row=row, column=0, padx=4, pady=4)
        ttk.Entry(parent, textvariable=variable).grid(row=row, column=1, padx=4, pady=4, sticky="ew")
        def choose():
            path = filedialog.askopenfilename(title=label, filetypes=[("Python 파일", "*.py")])
            if path:
                variable.set(path)
        ttk.Button(parent, text="찾아보기", command=choose).grid(row=row, column=2, padx=4, pady=4)

    def choose_folder(self):
        path = filedialog.askdirectory(title="학생 답안 폴더 선택")
        if path:
            self.students_dir.set(path)

    def choose_students(self):
        if not self.prepare_assessment():
            return
        if not self.students_dir.get():
            self.choose_folder()
        if not self.students_dir.get():
            return
        paths = sorted(Path(self.students_dir.get()).glob("PC*.py"))
        if not paths:
            messagebox.showwarning("학생 답안 없음", "선택한 폴더에서 PC로 시작하는 .py 파일을 찾지 못했습니다.")
            return
        form_mappings = infer_form_mappings(paths, self.assessment) if self.assessment else {}
        self.results = [
            grade_student(path, self.rules, self.assessment, form_mappings) for path in paths
        ]
        self.tree.delete(*self.tree.get_children())
        for student in sorted(self.results, key=lambda item: item.student_id):
            scores = [
                next((q.earned for q in student.questions if q.form_number == i), 0)
                for i in range(1, len(self.question_ids) + 1)
            ]
            self.tree.insert("", "end", values=(
                student.student_id, student.name, student.exam_type, *scores,
                student.total, "; ".join(student.notes),
            ))
        self.status.set(
            f"{len(self.results)}명 채점 완료 · {len(self.question_ids)}문항 · 총 {total_max(self.rules)}점"
        )

    def save(self):
        if not self.results:
            messagebox.showwarning("채점 결과 없음", "먼저 학생 답안을 채점하세요.")
            return
        path = filedialog.asksaveasfilename(
            title="엑셀 저장", defaultextension=".xlsx", initialfile="수행평가_채점결과.xlsx",
            filetypes=[("Excel 파일", "*.xlsx")],
        )
        if not path:
            return
        try:
            export_xlsx(self.results, path, self.rules)
        except Exception as exc:
            messagebox.showerror("저장 실패", str(exc))
            return
        types = "·".join(sorted({student.exam_type for student in self.results}))
        messagebox.showinfo("저장 완료", f"{types} 유형별 시트로 저장했습니다.\n{path}")


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--students-dir")
    parser.add_argument("--answer")
    parser.add_argument("--paper")
    parser.add_argument("--output")
    parser.add_argument("--json-output")
    args, _ = parser.parse_known_args()
    if args.students_dir and (args.output or args.json_output):
        assessment = None
        if args.answer and args.paper:
            assessment = build_assessment_spec(args.answer, args.paper)
            storage_id = "legacy" if assessment.mode == "legacy" else assessment.assessment_id
            rules = load_rules(storage_id, assessment.default_rules)
        else:
            rules = load_rules()
        paths = sorted(Path(args.students_dir).glob("PC*.py"))
        form_mappings = infer_form_mappings(paths, assessment) if assessment else {}
        results = [grade_student(path, rules, assessment, form_mappings) for path in paths]
        if args.output:
            export_xlsx(results, args.output, rules)
        if args.json_output:
            payload = []
            for student in results:
                payload.append({
                    "filename": student.filename,
                    "student_id": student.student_id,
                    "name": student.name,
                    "exam_type": student.exam_type,
                    "total": student.total,
                    "notes": student.notes,
                    "questions": [{
                        "form_number": question.form_number,
                        "canonical_number": question.canonical_number,
                        "earned": question.earned,
                        "maximum": question.maximum,
                        "criteria": [item.__dict__ for item in question.criteria],
                    } for question in student.questions],
                })
            Path(args.json_output).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"{len(results)} students graded")
        return
    GraderApp().mainloop()


if __name__ == "__main__":
    main()
