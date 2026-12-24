import os
from pathlib import Path

import streamlit as st
import pytesseract

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

os.environ["TESSDATA_PREFIX"] = str(Path(__file__).resolve().parent / "tessdata")

from image_processing import extract_text
from information_extraction import extract_information

st.set_page_config(page_title="Business Card Scanner", page_icon="📇", layout="centered")
st.title("Business Card Scanner")
st.write("Upload a business card image to read and organize its contact information.")

language = st.selectbox("Card language", ["English", "Arabic", "Arabic + English"])
lang = {"English": "eng", "Arabic": "ara", "Arabic + English": "ara+eng"}[language]

uploaded_file = st.file_uploader(
    "Choose a business card image",
    type=["png", "jpg", "jpeg", "bmp", "webp"]
)

if uploaded_file is not None:
    st.image(uploaded_file, caption="Uploaded business card", use_container_width=True)

if uploaded_file is not None and st.button("Read Card", type="primary"):
    try:
        with st.spinner("Reading the card... this may take a little time"):
            ocr_result = extract_text(uploaded_file.getvalue(), lang=lang)
            st.session_state["raw_ocr_text"] = ocr_result["raw_text"]
            st.session_state["edited_ocr_text"] = ocr_result["raw_text"]
            st.session_state["ocr_confidence"] = ocr_result["confidence"]
            st.session_state["ocr_variant"] = ocr_result["selected_variant"]
            st.session_state["ocr_rotation"] = ocr_result["rotation_degrees"]
            st.session_state["fields"] = extract_information(ocr_result["raw_text"])
            for field_name, value in st.session_state["fields"].items():
                st.session_state[f"field_{field_name}"] = value
    except Exception as error:
        st.error(f"Could not read this image: {error}")
        st.info("Check that Tesseract OCR is installed and available on your computer.")

if "raw_ocr_text" in st.session_state:
    st.subheader("1. Text detected by OCR")
    edited_text = st.text_area(
        "You can correct the text before extracting the fields:",
        height=160,
        key="edited_ocr_text",
    )

    if st.button("Extract Information"):
        st.session_state["fields"] = extract_information(edited_text)
        for field_name, value in st.session_state["fields"].items():
            st.session_state[f"field_{field_name}"] = value

    st.caption(
        f"OCR confidence: {st.session_state.get('ocr_confidence', 0):.1f}% · "
        f"Image variant: {st.session_state.get('ocr_variant', '-')} · "
        f"Rotation: {st.session_state.get('ocr_rotation', 0)}°"
    )

    st.subheader("2. Extracted information")
    st.write("Review the results and edit any field that was not read correctly.")
    fields = st.session_state.get("fields", {})
    for field_name in ["Name", "Company", "Job Title", "Phone", "Email", "Website", "Address"]:
        st.session_state.setdefault(f"field_{field_name}", fields.get(field_name, "Not found"))
        st.text_input(field_name, key=f"field_{field_name}")

    st.success("Done. Check the extracted fields before using or saving them.")
