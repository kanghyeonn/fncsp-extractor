import win32com.client as win32
import os

def hwp_to_pdf(hwp_path, pdf_path):
    # 한글 객체 생성
    hwp = win32.gencache.EnsureDispatch("HWPFrame.HwpObject")

    # 보안 모듈 등록 (필수)
    hwp.RegisterModule("FilePathCheckDLL", "FileAuto")

    # 파일 열기
    hwp.Open(hwp_path)

    # PDF로 저장 (옵션 필요 없음)
    hwp.SaveAs(pdf_path, "PDF")

    # 한글 종료
    hwp.Quit()

    print("변환 완료:", pdf_path)

# 실행
# hwp_to_pdf(
#     r"C:\workspace\fncsp_rag\extractors\data\53.hwp",
#     r"C:\workspace\fncsp_rag\extractors\data\53.pdf"
# )
