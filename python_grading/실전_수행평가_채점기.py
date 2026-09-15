from __future__ import annotations

import argparse
import ast
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


FORM_TO_CANONICAL = {
    "홀수형": {i: i for i in range(1, 11)},
    "짝수형": {1: 3, 2: 10, 3: 6, 4: 9, 5: 1, 6: 2, 7: 8, 8: 7, 9: 4, 10: 5},
}

QUESTION_MAX = {1: 1, 2: 1, 3: 3, 4: 2, 5: 1, 6: 1, 7: 1, 8: 1, 9: 1, 10: 1}
QUESTION_TITLES = {
    1: "format()", 2: "정수 형변환", 3: "인구수와 f-string", 4: "% 서식과 소수점",
    5: "print sep", 6: "몫·나머지 연산", 7: "print end", 8: "나이 형변환",
    9: "비교·논리 연산", 10: "문자열 연산",
}


@dataclass
class CriterionResult:
    label: str
    earned: float
    maximum: float
    reason: str


@dataclass
class QuestionResult:
    form_number: int
    canonical_number: int
    criteria: list[CriterionResult] = field(default_factory=list)

    @property
    def earned(self) -> float:
        return sum(item.earned for item in self.criteria)

    @property
    def maximum(self) -> float:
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
    def total(self) -> float:
        return sum(question.earned for question in self.questions)


def read_text(path: str | Path) -> str:
    raw = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "cp949", "utf-8"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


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


def active_code(block: str) -> str:
    lines = []
    for line in block.splitlines():
        if line.lstrip().startswith("#"):
            continue
        code = split_code_comment(line).strip()
        if not code or "[문제" in code:
            continue
        lines.append(code)
    return "\n".join(lines)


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


def result(label: str, ok: bool, reason_ok: str, reason_bad: str, points: float = 1) -> CriterionResult:
    return CriterionResult(label, points if ok else 0, points, reason_ok if ok else reason_bad)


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


def grade_student(path: str | Path) -> StudentResult:
    text = read_text(path)
    student_id, name, identity_repaired = identity_from_filename(path)
    if text.lstrip().startswith("Python ") or "========================================= RESTART:" in text:
        exam_type = detect_type(path, text, {})
        questions = [
            QuestionResult(form_no, FORM_TO_CANONICAL.get(exam_type, FORM_TO_CANONICAL["홀수형"])[form_no], [
                CriterionResult("소스 코드", 0, QUESTION_MAX[FORM_TO_CANONICAL.get(exam_type, FORM_TO_CANONICAL["홀수형"])[form_no]], "파이썬 소스가 아닌 실행 기록")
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
            criteria = [CriterionResult("미작성", 0, QUESTION_MAX[canonical], "문항을 찾지 못함")]
        else:
            criteria = grade_canonical(canonical, block)
            if not active_code(block):
                for item in criteria:
                    item.reason = "문항 전체가 주석 처리되었거나 미작성"
        questions.append(QuestionResult(form_no, canonical, criteria))
    if exam_type == "유형 미확인":
        notes.append("홀수형·짝수형을 자동 확인하지 못해 홀수형 순서로 임시 채점")
    if len(sections) < 10:
        notes.append(f"문항 표식 {len(sections)}/10개 확인")
    return StudentResult(Path(path).name, student_id, name, exam_type, questions, notes)


def export_xlsx(results: list[StudentResult], output_path: str | Path) -> None:
    try:
        from openpyxl import Workbook
        from openpyxl.formatting.rule import CellIsRule
        from openpyxl.styles import Alignment, Font, PatternFill
        from openpyxl.utils import get_column_letter
    except ImportError as exc:
        raise RuntimeError("엑셀 저장 구성요소가 없습니다. 프로그램을 다시 설치해 주세요.") from exc

    workbook = Workbook()
    workbook.remove(workbook.active)
    for exam_type in ("홀수형", "짝수형"):
        sheet = workbook.create_sheet(exam_type)
        members = sorted((row for row in results if row.exam_type == exam_type), key=lambda row: row.student_id)
        headers = ["학번", "이름", "파일명"]
        headers += [f"{number}번\n({QUESTION_MAX[FORM_TO_CANONICAL[exam_type][number]]}점)" for number in range(1, 11)]
        headers += ["총점", "확인사항", "세부 판정"]
        sheet.append(headers)
        for student in members:
            scores = {question.form_number: question.earned for question in student.questions}
            failed = []
            for question in student.questions:
                for item in question.criteria:
                    if item.earned < item.maximum:
                        failed.append(f"{question.form_number}번 {item.label}: {item.reason}")
            sheet.append([
                student.student_id, student.name, student.filename,
                *[scores.get(number, 0) for number in range(1, 11)],
                student.total, "; ".join(student.notes), "; ".join(failed),
            ])

        sheet.freeze_panes = "D2"
        sheet.auto_filter.ref = f"A1:P{max(1, sheet.max_row)}"
        sheet.sheet_view.showGridLines = False
        dark = PatternFill("solid", fgColor="1F4E78")
        for cell in sheet[1]:
            cell.fill = dark
            cell.font = Font(color="FFFFFF", bold=True)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sheet.row_dimensions[1].height = 34
        widths = [12, 12, 38] + [10] * 10 + [10, 28, 75]
        for index, width in enumerate(widths, 1):
            sheet.column_dimensions[get_column_letter(index)].width = width
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=cell.column >= 15)
        if sheet.max_row >= 2:
            sheet.conditional_formatting.add(
                f"N2:N{sheet.max_row}",
                CellIsRule(operator="lessThan", formula=["13"], fill=PatternFill("solid", fgColor="FFF2CC")),
            )
    workbook.save(output_path)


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
        ttk.Label(actions, textvariable=self.status).pack(side="right")

        self.tree = ttk.Treeview(
            frame,
            columns=("id", "name", "type", *[f"q{i}" for i in range(1, 11)], "total", "note"),
            show="headings",
        )
        columns = [("id", "학번", 80), ("name", "이름", 80), ("type", "유형", 65)]
        columns += [(f"q{i}", f"{i}번", 48) for i in range(1, 11)]
        columns += [("total", "총점", 60), ("note", "확인사항", 270)]
        for key, label, width in columns:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, anchor="center" if key != "note" else "w")
        self.tree.pack(fill="both", expand=True)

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
        if not self.answer_path.get() or not self.paper_path.get():
            messagebox.showwarning("기준 파일 필요", "정답 파일과 시험지 하나를 먼저 선택하세요.")
            return
        if not self.students_dir.get():
            self.choose_folder()
        if not self.students_dir.get():
            return
        paths = sorted(Path(self.students_dir.get()).glob("PC*.py"))
        if not paths:
            messagebox.showwarning("학생 답안 없음", "선택한 폴더에서 PC로 시작하는 .py 파일을 찾지 못했습니다.")
            return
        self.results = [grade_student(path) for path in paths]
        self.tree.delete(*self.tree.get_children())
        for student in sorted(self.results, key=lambda item: item.student_id):
            scores = [next(q.earned for q in student.questions if q.form_number == i) for i in range(1, 11)]
            self.tree.insert("", "end", values=(
                student.student_id, student.name, student.exam_type, *scores,
                student.total, "; ".join(student.notes),
            ))
        self.status.set(f"{len(self.results)}명 채점 완료")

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
            export_xlsx(self.results, path)
        except Exception as exc:
            messagebox.showerror("저장 실패", str(exc))
            return
        messagebox.showinfo("저장 완료", f"홀수형·짝수형 두 시트로 저장했습니다.\n{path}")


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--students-dir")
    parser.add_argument("--output")
    parser.add_argument("--json-output")
    args, _ = parser.parse_known_args()
    if args.students_dir and (args.output or args.json_output):
        paths = sorted(Path(args.students_dir).glob("PC*.py"))
        results = [grade_student(path) for path in paths]
        if args.output:
            export_xlsx(results, args.output)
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
