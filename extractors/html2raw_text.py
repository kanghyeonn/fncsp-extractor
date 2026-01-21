from bs4 import BeautifulSoup
from typing import List, Dict
"""
원본에서 하나의 테이블이 페이지가 넘어감에 따라 잘려서 html로 변환시 두개의 테이블로 인식되는 경우 테이블을 병합해주는 코드
headers_to_merge에 테이블 병합이 필요한 헤더값들을 다 넣어줘야 함

ex) 창업아이템 비즈니스 모델이 잘린다면
headers_to_merge = ["핵심 파트너", "핵심 활동", "핵심 자원", "가치 제안", "고객 관계", "마케팅 채널", "고객 세그먼트", "비용 구조", "수익 구조"] 와 같이 구성
"""

mapping1 = {
    "회사 개요": "회사 이름",
    "회사 연혁": "년도",
    "CEO 일반 현황": "CEO 이름",
    "창업아이템 소개": "창업 아이템명",
    "타겟 시장별 매출액": "타겟 시장",
    "투자 유치 전략": "투자 유치 계획",
    "창업아이템 비즈니스 모델": "핵심 파트너",
    "TAM": "시장 정의",
    "SAM": "시장 정의",
    "SOM": "시장 정의",
    "SWOT 전략": "강점",
    "경쟁분석 워크시트": "제품/서비스",
    "마케팅 전략": "사용할 마케팅 전략",
    "광고 전략": "사용할 광고 전략"
}

headers_to_merge = ["핵심 파트너", "핵심 활동", "핵심 자원", "가치 제안", "고객 관계", "마케팅 채널", "고객 세그먼트", "비용 구조", "수익 구조"]

mapping2 = {
    "학력" : "학위",
    "창업 관련 교육 이수 여부" : "교육명",
    "창업 전 직무 유형" : "창업 전 직장",
    "창업 관련 수상 실적" : "수상 연/월",
    "인력 구성 현황" : "성명",
    "보유 지식재산권" : "특허 구분",
    "보유 지적재산권 세부 현황" : "보유 지적재산권명"
}

start_keywords = ["창업아이템 개발동기", "핵심 키워드", "핵심 키워드 설명", "핵심 서비스 제품의 주요 목표 고객"]
end_keywords = ["2-3.", "2-3-2.", "3. 성장 전략", "3-1-2."]

from bs4 import BeautifulSoup
from typing import Dict, List, Any


def extract_sections_by_mapping_with_merge(
    html_path: str,
    mapping: Dict[str, str],
    headers_to_merge: List[str],
) -> Dict[str, Any]:
    """
    mapping + headers_to_merge 규칙에 따라
    섹션별 테이블 데이터를 추출/병합하여 반환

    반환 예:
    {
        "학력": [ {...}, {...} ],
        "인력 구성 현황": [ {...}, {...} ],
        "창업 아이템 비즈니스 모델": { ... },
        "TAM": { ... },
        "SAM": { ... },
        "SOM": { ... }
    }
    """

    # -------------------------------------------------
    # 내부 유틸 1: 섹션 테이블 추출
    # -------------------------------------------------
    def extract_section_tables(html_path: str, section_name: str):
        with open(html_path, "r", encoding="utf-8") as f:
            soup = BeautifulSoup(f, "html.parser")

        tables = soup.find_all("table")
        matched_tables = []

        for table in tables:
            thead = table.find("thead")
            if not thead:
                continue

            ths = thead.find_all("th")
            if not ths:
                continue

            first_th_text = ths[0].get_text(" ", strip=True)
            if first_th_text.startswith(section_name):
                matched_tables.append(table)

        if not matched_tables:
            raise ValueError(f"섹션 '{section_name}' 테이블을 찾을 수 없습니다.")

        all_results = []

        for table in matched_tables:
            result = {}

            # thead (key-value)
            thead = table.find("thead")
            if thead:
                ths = thead.find_all("th")
                if len(ths) % 2 == 0:
                    for i in range(0, len(ths), 2):
                        key = ths[i].get_text(" ", strip=True)
                        value = ths[i + 1].get_text(" ", strip=True)
                        result[key] = value

            # tbody
            tbody = table.find("tbody")
            if tbody:
                for row in tbody.find_all("tr"):
                    cols = [
                        c.get_text(" ", strip=True)
                        for c in row.find_all(["td", "th"])
                    ]

                    if len(cols) == 2:
                        result[cols[0]] = cols[1]
                    elif len(cols) == 4:
                        result[cols[0]] = cols[1]
                        result[cols[2]] = cols[3]

            if result:
                all_results.append(result)

        return all_results

    # -------------------------------------------------
    # 내부 유틸 2: 여러 테이블 병합
    # -------------------------------------------------
    def merge_section_tables_safe(html_path: str, headers_to_merge: List[str]):
        merged = {}

        for header in headers_to_merge:
            try:
                tables = extract_section_tables(html_path, header)
            except ValueError:
                continue

            for table_dict in tables:
                for key, value in table_dict.items():
                    if key not in merged:
                        merged[key] = [value]
                    elif value not in merged[key]:
                        merged[key].append(value)

        return {k: " ".join(v) for k, v in merged.items()}

    # -------------------------------------------------
    # 메인 로직
    # -------------------------------------------------
    results: Dict[str, Any] = {}

    for section_name, header_key in mapping.items():
        try:
            # 1️⃣ 비즈니스 모델 (merge)
            if header_key in headers_to_merge:
                results["창업 아이템 비즈니스 모델"] = merge_section_tables_safe(
                    html_path, headers_to_merge
                )

            # 2️⃣ TAM / SAM / SOM (순서 고정)
            elif section_name in ("TAM", "SAM", "SOM"):
                tables = extract_section_tables(html_path, header_key)

                index_map = {"TAM": 0, "SAM": 1, "SOM": 2}
                idx = index_map[section_name]

                if len(tables) > idx:
                    results[section_name] = tables[idx]

            # 3️⃣ 일반 섹션
            else:
                results[section_name] = extract_section_tables(
                    html_path, header_key
                )

        except ValueError:
            # 섹션 단위 실패는 무시
            continue

    return results


def extract_header_value_tables_by_mapping(
    html_path: str,
    mapping: Dict[str, str],
) -> Dict[str, List[Dict[str, str]]]:
    """
    mapping = {
        "섹션명": "대표 헤더명",
        ...
    }

    HTML에서 각 섹션에 해당하는 header-value 테이블을 찾아
    {
        "섹션명": [ {col: value, ...}, ... ],
        ...
    }
    형태로 반환
    """
    with open(html_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")

    tables = soup.find_all("table")
    results: Dict[str, List[Dict[str, str]]] = {}

    for section_name, header_keyword in mapping.items():
        target_table = None

        # 1) 해당 섹션 테이블 찾기
        for table in tables:
            table_text = table.get_text(" ", strip=True)
            if header_keyword in table_text:
                target_table = table
                break

        if target_table is None:
            # 섹션별로 실패 허용 (전체 중단 방지)
            results[section_name] = []
            continue

        # 2) thead 추출
        thead = target_table.find("thead")
        if not thead:
            results[section_name] = []
            continue

        header_cols = [
            th.get_text(" ", strip=True)
            for th in thead.find_all("th")
        ]

        # 3) tbody → row dict 생성
        tbody = target_table.find("tbody")
        section_rows: List[Dict[str, str]] = []

        for row in tbody.find_all("tr"):
            cols = [
                td.get_text(" ", strip=True)
                for td in row.find_all("td")
            ]

            if len(cols) != len(header_cols):
                continue

            row_dict = {
                header_cols[i]: cols[i]
                for i in range(len(header_cols))
            }
            section_rows.append(row_dict)

        results[section_name] = section_rows

    return results


def extract_sections_between_keywords(
    html_path: str,
    start_keywords: List[str],
    end_keywords: List[str],
) -> List[Dict[str, str]]:
    """
    HTML에서 start_keywords ~ end_keywords 사이의 텍스트를 추출하여
    [{'section': ..., 'text': ...}] 형태로 반환
    """

    # HTML 읽기
    with open(html_path, "r", encoding="utf-8") as f:
        soup = BeautifulSoup(f, "html.parser")

    # 모든 text-content 블록을 하나의 텍스트로 합침
    text_blocks = soup.find_all("div", class_="text-content")
    full_text = ""
    for block in text_blocks:
        full_text += block.get_text("\n") + "\n"

    results = []

    for i in range(len(start_keywords)):
        start_keyword = start_keywords[i]
        end_keyword = end_keywords[i]

        # 시작 키워드 위치
        start_index = full_text.find(start_keyword)
        try:
            if start_index == -1:
                raise ValueError(f"시작 키워드 '{start_keyword}'를 찾을 수 없습니다.")

            # 끝 키워드 위치
            end_index = full_text.find(end_keyword, start_index)
            if end_index == -1:
                raise ValueError(f"끝 키워드 '{end_keyword}'를 찾을 수 없습니다.")
        except ValueError:
            continue

        # 텍스트 추출
        extracted = full_text[
            start_index + len(start_keyword) : end_index
        ].strip()

        # 결과 저장
        results.append(
            {
                "section": start_keyword,
                "text": " ".join(extracted.split()),
            }
        )

    return results