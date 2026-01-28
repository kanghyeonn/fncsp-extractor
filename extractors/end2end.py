import os
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
import logging
import unicodedata

# 기존 모듈 import
from hwp2pdf import hwp_to_pdf
from pdf2thml import pdf_tables_to_html
from html2raw_text import (
    extract_sections_by_mapping_with_merge,
    extract_sections_between_keywords,
    extract_header_value_tables_by_mapping,
    mapping1,
    mapping2,
    headers_to_merge,
    start_keywords,
    end_keywords,
)
from raw_text2structure_text import convert_business_plan_to_chunks
from make_vector_chunk import build_vector_chunks
from models.embeddings import load_model, embed
from repository.postgres import get_connection, disconnect, insert_data
import json, re


# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def extract_biz_no_from_filename(filename: str) -> Optional[str]:
    """
    파일명에 포함된 사업자번호(10자리)를 추출.
    예) "사업계획서_810-86-02715_자취남.pdf" -> "8108602715"
        "8108602715_사업계획서.hwp" -> "8108602715"
    """
    # 1) 하이픈 포함 형태(3-2-5) 우선 매칭
    m = re.search(r'(?<!\d)(\d{3})\s*-\s*(\d{2})\s*-\s*(\d{5})(?!\d)', filename)
    if m:
        return ''.join(m.groups())  # 10자리로 정규화

    # 2) 순수 10자리 매칭
    m = re.search(r'(?<!\d)(\d{10})(?!\d)', filename)
    if m:
        return m.group(1)

    return None

def print_non_business_plan_files(base_dir: str) -> None:
    """
    '사업계획서'가 포함되지 않은 파일들의 이름 출력
    """
    base_path = Path(base_dir)

    if not base_path.exists() or not base_path.is_dir():
        logger.error(f"유효하지 않은 디렉토리: {base_dir}")
        return

    non_targets = []

    for file in base_path.rglob("*"):
        if file.is_file():
            if "사업계획서" not in file.name:
                non_targets.append(file.name)

    if not non_targets:
        logger.info("사업계획서가 아닌 파일이 없습니다.")
    else:
        logger.info("사업계획서가 아닌 파일 목록:")
        for name in non_targets:
            logger.info(f"- {name}")

# =====================================================
# 1. 사업계획서 파일 탐색
# =====================================================
def find_business_plan_files(base_dir: str) -> List[Path]:
    """
    사업계획서 폴더 안에서
    '사업계획서'라는 단어가 포함된 파일만 찾기
    """
    try:
        base_path = Path(base_dir)

        if not base_path.exists():
            raise FileNotFoundError(f"디렉토리를 찾을 수 없습니다: {base_dir}")

        if not base_path.is_dir():
            raise NotADirectoryError(f"디렉토리가 아닙니다: {base_dir}")

        targets = []

        KEYWORD = "사업계획서"

        for file in base_path.rglob("*"):
            if not file.is_file():
                continue

            filename = unicodedata.normalize("NFC", file.name)
            keyword = unicodedata.normalize("NFC", KEYWORD)

            if keyword in filename and file.suffix.lower() in (".hwp", ".pdf"):
                targets.append(file)

        if not targets:
            logger.warning(f"'{base_dir}'에서 사업계획서 파일을 찾을 수 없습니다.")
        else:
            logger.info(f"{len(targets)}개의 사업계획서 파일을 찾았습니다.")

        return targets

    except Exception as e:
        logger.error(f"파일 탐색 중 오류 발생: {e}")
        return []


# =====================================================
# 2. HWP → PDF
# =====================================================
def ensure_pdf(file_path: Path, output_dir: Path) -> Path:
    """
    hwp면 pdf로 변환, pdf면 그대로 사용
    """
    try:
        output_dir.mkdir(parents=True, exist_ok=True)

        if file_path.suffix.lower() == ".pdf":
            logger.info(f"이미 PDF 파일입니다: {file_path.name}")
            return file_path

        pdf_path = output_dir / f"{file_path.stem}.pdf"

        # PDF가 이미 존재하면 재변환 스킵
        if pdf_path.exists():
            logger.info(f"기존 PDF 사용: {pdf_path.name}")
            return pdf_path

        logger.info(f"HWP → PDF 변환 시작: {file_path.name}")
        hwp_to_pdf(str(file_path), str(pdf_path))

        if not pdf_path.exists():
            raise FileNotFoundError(f"PDF 변환 실패: {pdf_path}")

        return pdf_path

    except Exception as e:
        logger.error(f"PDF 변환 중 오류 발생 ({file_path.name}): {e}")
        raise


# =====================================================
# 3. PDF → HTML
# =====================================================
def convert_pdf_to_html(pdf_path: Path, output_dir: Path) -> Path:
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        html_path = output_dir / f"{pdf_path.stem}.html"

        # HTML이 이미 존재하면 재변환 스킵
        if html_path.exists():
            logger.info(f"기존 HTML 사용: {html_path.name}")
            return html_path

        logger.info(f"PDF → HTML 변환 시작: {pdf_path.name}")
        pdf_tables_to_html(str(pdf_path), str(html_path))

        if not html_path.exists():
            raise FileNotFoundError(f"HTML 변환 실패: {html_path}")

        return html_path

    except Exception as e:
        logger.error(f"HTML 변환 중 오류 발생 ({pdf_path.name}): {e}")
        raise


# =====================================================
# 4. HTML → 구조화 텍스트 추출
# =====================================================
def extract_business_plan_text(html_path: Path) -> Tuple[Dict[str, Any], List[Dict[str, str]], str]:
    """
    테이블 + 본문 텍스트를 모두 추출
    """
    try:
        if not html_path.exists():
            raise FileNotFoundError(f"HTML 파일을 찾을 수 없습니다: {html_path}")

        # 1) 테이블 기반 섹션
        try:
            table_sections = extract_sections_by_mapping_with_merge(
                html_path=str(html_path),
                mapping=mapping1,
                headers_to_merge=headers_to_merge,
            )
        except Exception as e:
            logger.warning(f"테이블 섹션 추출 실패: {e}")
            table_sections = {}

        # 회사 이름 추출 (실패 시 기본값)
        try:
            company_name = table_sections.get('회사 개요', [{}])[0].get('회사 이름', 'Unknown')
        except (KeyError, IndexError, TypeError) as e:
            logger.warning(f"회사 이름 추출 실패, 기본값 사용: {e}")
            company_name = html_path.stem  # 파일명 사용

        # 2) 추가 테이블 (학력, 수상 등)
        try:
            extra_sections = extract_header_value_tables_by_mapping(
                html_path=str(html_path),
                mapping=mapping2
            )
        except Exception as e:
            logger.warning(f"추가 테이블 추출 실패: {e}")
            extra_sections = {}

        # 3) 본문 텍스트 섹션
        try:
            text_sections = extract_sections_between_keywords(
                html_path=str(html_path),
                start_keywords=start_keywords,
                end_keywords=end_keywords,
            )
        except Exception as e:
            logger.warning(f"본문 텍스트 추출 실패: {e}")
            text_sections = []

        # 결과 병합
        result = {}
        result.update(table_sections)
        result.update(extra_sections)

        if not result and not text_sections:
            logger.warning(f"추출된 데이터가 없습니다: {html_path.name}")

        return result, text_sections, company_name

    except Exception as e:
        logger.error(f"텍스트 추출 중 오류 발생 ({html_path.name}): {e}")
        raise


# =====================================================
# 5. 벡터 DB 저장용 텍스트 생성
# =====================================================
def make_vector_text(data: Dict[str, Any]) -> List[Dict[str, str]]:
    """
    최종적으로 벡터 DB에 넣을 chunk 생성
    """
    try:
        if not data:
            logger.warning("변환할 데이터가 비어있습니다.")
            return []

        chunks = convert_business_plan_to_chunks(data)
        logger.info(f"{len(chunks)}개의 청크 생성 완료")
        return chunks

    except Exception as e:
        logger.error(f"벡터 텍스트 생성 중 오류 발생: {e}")
        return []


# =====================================================
# 6. 확인용 결과 저장
# =====================================================
def save_chunks_per_business_plan(
        chunks: List[Dict[str, str]],
        output_dir: Path,
        business_plan_name: str,
) -> None:
    """
    사업계획서 1개당 결과를 하나의 파일로 저장
    """
    try:
        if not chunks:
            logger.warning(f"저장할 청크가 없습니다: {business_plan_name}")
            return

        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"{business_plan_name}.json"

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(
                chunks,
                f,
                ensure_ascii=False,
                indent=2,
            )

        logger.info(f"✓ 저장 완료: {output_path} ({len(chunks)}개 청크)")

    except Exception as e:
        logger.error(f"파일 저장 중 오류 발생 ({business_plan_name}): {e}")


# =====================================================
# 파이프라인 실행 함수
# =====================================================
def run_pipeline(
        business_plan_dir: str,
        work_dir: str,
) -> List[Dict[str, str]]:
    """
    전체 파이프라인 실행
    """
    try:
        logger.info("=" * 60)
        logger.info("파이프라인 시작")
        logger.info("=" * 60)

        business_files = find_business_plan_files(business_plan_dir)

        if not business_files:
            logger.error("처리할 사업계획서 파일이 없습니다.")
            return []

        all_chunks = []
        work_dir = Path(work_dir)
        pdf_dir = work_dir / "pdf"
        html_dir = work_dir / "html"
        output_dir = work_dir / "output"

        success_count = 0
        fail_count = 0

        model = load_model()
        conn = get_connection()

        for idx, file_path in enumerate(business_files, 1):
            logger.info(f"\n{'=' * 60}")
            logger.info(f"[{idx}/{len(business_files)}] 처리 시작: {file_path.name}")
            logger.info(f"{'=' * 60}")

            plan_name = file_path.stem

            biz_no = extract_biz_no_from_filename(file_path.name)

            if not biz_no:
                logger.warning(f"파일명에서 사업자번호를 찾지 못했습니다: {file_path.name}")
                continue
            else:
                logger.info(f"추출된 사업자번호: {biz_no}")

            try:
                # 1. PDF 확보
                pdf_path = ensure_pdf(file_path, pdf_dir)

                # 2. HTML 변환
                html_path = convert_pdf_to_html(pdf_path, html_dir)

                # 3. 텍스트 추출
                extracted_data, text_extracted_data, company_name = extract_business_plan_text(html_path)

                # 4. 벡터 DB용 문장화
                chunks = make_vector_text(extracted_data) + text_extracted_data

                if not chunks:
                    logger.warning(f"생성된 청크가 없습니다: {plan_name}")
                    fail_count += 1
                    continue

                # 5. 벡터 DB용 문서 생성
                structured_chunks = build_vector_chunks(chunks, company_name)

                if biz_no:
                    for ch in structured_chunks:
                        ch["metadata"]["biz_no"] = biz_no

                # 6. 사업계획서별 파일 저장
                save_chunks_per_business_plan(
                    chunks=structured_chunks,
                    output_dir=output_dir,
                    business_plan_name=plan_name,
                )

                # 7. 벡터DB에 저장
                insert_data(
                    conn=conn,
                    model=model,
                    doc=structured_chunks
                )

                if idx % 100 == 0:
                    conn.commit()

                all_chunks.extend(structured_chunks)
                success_count += 1
                logger.info(f"✓ 처리 완료: {plan_name}")


            except Exception as e:
                logger.error(f"✗ 처리 실패: {plan_name} - {e}")
                fail_count += 1
                continue

        conn.commit()
        disconnect(conn)


        logger.info(f"\n{'=' * 60}")
        logger.info("파이프라인 완료")
        logger.info(f"성공: {success_count}개 | 실패: {fail_count}개")
        logger.info(f"총 생성된 chunk 수: {len(all_chunks)}")
        logger.info(f"{'=' * 60}")

        return all_chunks

    except Exception as e:
        logger.error(f"파이프라인 실행 중 치명적 오류 발생: {e}")
        raise


# =====================================================
# 실행 예시
# =====================================================
if __name__ == "__main__":

    # 사업계획서가 아닌 파일들 출력
    # print_non_business_plan_files(r"C:\workspace\fncsp_rag\extractors\사업계획서")

    try:
        chunks = run_pipeline(
            business_plan_dir=r"C:\workspace\fncsp_extractor\extractors\사업계획서",
            work_dir=r"C:\workspace\fncsp_extractor\extractors",
        )

    except Exception as e:
        logger.error(f"프로그램 실행 실패: {e}")
        exit(1)