import streamlit as st
import pandas as pd
import os
import sys
import re
from dotenv import load_dotenv

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import database
import ai_agent

# Initialize database on startup
database.init_db()

# Load env file if exists
load_dotenv()

# Page config
st.set_page_config(
    page_title="Quản lý Tài liệu Đào tạo Y khoa - Bạch Mai",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Load CSS stylesheet
def load_css(file_name):
    if os.path.exists(file_name):
        with open(file_name, "r", encoding="utf-8") as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

load_css("style.css")

# Session State Initialization
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []
if "selected_program_id" not in st.session_state:
    st.session_state.selected_program_id = None
if "edit_mode" not in st.session_state:
    st.session_state.edit_mode = False

# Fetch default API Key if configured in environment
default_api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""

# --- SIDEBAR CONFIG ---
st.sidebar.markdown(
    """
    <div style='text-align: center; margin-bottom: 20px;'>
        <h2 style='color: #00796b; margin-bottom: 0;'>🏥 BV BẠCH MAI</h2>
        <small style='color: #546e7a;'>Hệ Thống Quản Lý Tài Liệu Đào Tạo</small>
    </div>
    """,
    unsafe_allow_html=True
)

st.sidebar.markdown("---")

# Navigation
page = st.sidebar.radio(
    "CHUYÊN MỤC",
    ["📊 Bảng điều khiển", "🔍 Tra cứu & Quản lý", "💬 Trợ lý AI thông minh"]
)

st.sidebar.markdown("---")

# API Configuration
st.sidebar.subheader("Cấu hình AI Agent")
api_key_input = st.sidebar.text_input(
    "Nhập Google/Gemini API Key:",
    value=default_api_key,
    type="password",
    help="Cung cấp API Key để sử dụng chatbot AI. Nếu không có, ứng dụng sẽ chạy ở chế độ Tìm kiếm cục bộ."
)

# Validation of API Key
is_ai_active = False
if api_key_input:
    # We cache the validation result in session state to avoid lag on every render
    if "api_key_valid" not in st.session_state or st.session_state.get("last_tested_key") != api_key_input:
        with st.sidebar.spinner("Đang xác thực API Key..."):
            valid = ai_agent.check_gemini_client(api_key_input)
            st.session_state.api_key_valid = valid
            st.session_state.last_tested_key = api_key_input
            
    if st.session_state.api_key_valid:
        st.sidebar.success("🤖 AI Agent: Hoạt động")
        is_ai_active = True
    else:
        st.sidebar.error("❌ API Key không hợp lệ")
else:
    st.sidebar.warning("⚠️ Chế độ Tìm kiếm nội bộ")

st.sidebar.markdown("---")

# Export Database Option
st.sidebar.subheader("Xuất dữ liệu")
export_filename = "Danh_muc_Dao_tao_2026_Cap_Nhat.xlsx"
if st.sidebar.button("📦 Xuất file Excel mới", use_container_width=True):
    with st.sidebar.spinner("Đang tạo file Excel..."):
        success = database.export_to_excel(export_filename)
        if success:
            st.sidebar.success(f"Đã xuất ra file: {export_filename}")
            # Show download button
            with open(export_filename, "rb") as f:
                st.sidebar.download_button(
                    label="⬇️ Tải file Excel",
                    data=f,
                    file_name=export_filename,
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True
                )
        else:
            st.sidebar.error("Lỗi xuất file Excel")

st.sidebar.markdown(
    """
    <div style='position: fixed; bottom: 10px; width: 260px; font-size: 0.8rem; text-align: center; color: #90a4ae;'>
        Phiên bản 1.0.0 © 2026 Viện ĐT-NCYD Bạch Mai
    </div>
    """,
    unsafe_allow_html=True
)

# --- PAGES IMPLEMENTATION ---

# Header block
st.markdown(
    f"""
    <div class="main-header">
        <h1>Hệ Thống Quản Lý & Xét Điều Kiện Đào Tạo 2026</h1>
        <p>Viện Đào tạo và Nghiên cứu Y Dược Bạch Mai — Quản lý chương trình đào tạo & Rà soát tài liệu chính thức</p>
    </div>
    """,
    unsafe_allow_html=True
)

if page == "📊 Bảng điều khiển":
    st.subheader("📊 Tổng quan & Thống kê số liệu")
    
    # Get stats from database
    stats = database.get_stats()
    
    # Render KPI Cards in custom CSS container
    # Compute counts
    total = stats["total"]
    doc_co = stats["status"].get("Có", 0)
    doc_thieu = stats["status"].get("Thiếu", 0)
    doc_chua_ro = stats["status"].get("Chưa rõ", 0)
    
    source_bm = stats["sources"].get("Của BVBM ban hành", 0)
    source_not_bm = stats["sources"].get("Không phải của BVBM ban hành", 0)
    
    st.markdown(
        f"""
        <div class="metric-container">
            <div class="metric-card">
                <div class="metric-title">Tổng số chương trình</div>
                <div class="metric-value">{total}</div>
                <div class="metric-subtitle">Chương trình đào tạo y khoa</div>
            </div>
            <div class="metric-card info">
                <div class="metric-title">Tài liệu đầy đủ (Có)</div>
                <div class="metric-value">{doc_co}</div>
                <div class="metric-subtitle">Đã rà soát & chính thức ({doc_co/total*100:.1f}%)</div>
            </div>
            <div class="metric-card warning">
                <div class="metric-title">Tài liệu còn thiếu</div>
                <div class="metric-value">{doc_thieu}</div>
                <div class="metric-subtitle">Cần bổ sung gấp ({doc_thieu/total*100:.1f}%)</div>
            </div>
            <div class="metric-card danger">
                <div class="metric-title">Nguồn ngoài BVBM</div>
                <div class="metric-value">{source_not_bm}</div>
                <div class="metric-subtitle">Do các đơn vị khác ban hành</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )
    
    # Visualization using charts
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
        st.markdown("##### 📌 Phân bố theo Cấp độ đào tạo")
        level_data = pd.DataFrame({
            "Cấp độ": list(stats["levels"].keys()),
            "Số lượng": list(stats["levels"].values())
        })
        st.bar_chart(level_data, x="Cấp độ", y="Số lượng", color="#00796b")
        st.markdown("</div>", unsafe_allow_html=True)
        
    with col2:
        st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
        st.markdown("##### 📁 Tình trạng tài liệu chính thức")
        status_data = pd.DataFrame({
            "Trạng thái": list(stats["status"].keys()),
            "Số lượng": list(stats["status"].values())
        })
        st.bar_chart(status_data, x="Trạng thái", y="Số lượng", color="#f57c00")
        st.markdown("</div>", unsafe_allow_html=True)
        
    # Additional Stats
    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    st.markdown("<div class='card-title'>🗂️ Danh mục chương trình đào tạo theo phân nhóm chuyên khoa</div>", unsafe_allow_html=True)
    
    section_data = []
    for k, v in stats["sections"].items():
        section_data.append({"Chương mục": k, "Số chương trình": v, "Tỷ lệ": f"{v/total*100:.1f}%"})
    df_sect = pd.DataFrame(section_data)
    st.dataframe(df_sect, use_container_width=True, hide_index=True)
    st.markdown("</div>", unsafe_allow_html=True)

    # Google Drive Curricular folder link card
    st.info(
        "📂 **Thư mục lưu trữ tài liệu gốc:**\n\n"
        "Tất cả tài liệu đào tạo chính thức được lưu trữ tập trung tại Google Drive Viện ĐT-NCYD Bạch Mai. "
        "Bạn có thể nhấp vào link sau để mở thư mục chương trình đào tạo: \n\n"
        "[👉 Truy cập thư mục chương trình đào tạo](https://drive.google.com/drive/folders/1DuaJG-kEKbQ7nXKQ27K-hDSB_TQ1i39N?usp=sharing)"
    )

elif page == "🔍 Tra cứu & Quản lý":
    st.subheader("🔍 Tra cứu & Quản lý Chương trình Đào tạo")
    
    # Filtering UI
    st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
    col_f1, col_f2, col_f3, col_f4 = st.columns(4)
    
    with col_f1:
        sections = ["Tất cả"] + database.get_sections()
        selected_section = st.selectbox("Chọn Phân nhóm chuyên ngành:", sections)
        section_filter = None if selected_section == "Tất cả" else selected_section
        
    with col_f2:
        levels = ["Tất cả", "Cơ bản", "Nâng cao", "Chuyên sâu"]
        selected_level = st.selectbox("Cấp độ đào tạo:", levels)
        level_filter = None if selected_level == "Tất cả" else selected_level
        
    with col_f3:
        statuses = ["Tất cả", "Có", "Thiếu", "Chưa rõ"]
        selected_status = st.selectbox("Trạng thái tài liệu chính thức:", statuses)
        status_filter = None if selected_status == "Tất cả" else selected_status
        
    with col_f4:
        sources = ["Tất cả", "Không phải của BVBM ban hành", "Của BVBM ban hành", "Thiếu", "Của BVBM và nguồn khác", "Chưa rõ"]
        selected_source = st.selectbox("Nguồn gốc ban hành:", sources)
        source_filter = None if selected_source == "Tất cả" else selected_source
        
    search_query = st.text_input("🔑 Nhập từ khóa tìm kiếm (Tên chương trình, đối tượng học viên, ghi chú...):")
    st.markdown("</div>", unsafe_allow_html=True)
    
    # Load and display programs
    programs = database.get_all_programs(
        search_query=search_query,
        section_filter=section_filter,
        level_filter=level_filter,
        status_filter=status_filter,
        source_filter=source_filter
    )
    
    df_p = pd.DataFrame(programs)
    
    if df_p.empty:
        st.warning("Không tìm thấy chương trình nào khớp với bộ lọc hiện tại.")
    else:
        # Show table size
        st.markdown(f"Found **{len(df_p)}** programs matching filters.")
        
        # Configure readable columns for UI display
        df_display = df_p.copy()
        # Add visual cue for whether document url is linked
        df_display["Liên kết tài liệu"] = df_display["document_url"].apply(lambda url: "🔗 Đã có link" if url else "❌ Chưa có link")
        df_display["Tài liệu cục bộ"] = df_display["local_file_path"].apply(lambda path: "💾 Đã tải lên" if path else "❌ Chưa có")
        
        # Select and reorder columns to display
        df_display_cols = [
            "id", "section", "tt_cn", "name", 
            "audience", "duration", "level", 
            "doc_status", "doc_source", "Liên kết tài liệu", "Tài liệu cục bộ", "review_note"
        ]
        df_display = df_display[df_display_cols]
        df_display.columns = [
            "ID (TT)", "Chương/Nhóm chuyên ngành", "TT CN", "Tên chương trình", 
            "Đối tượng học viên", "Thời lượng", "Cấp độ", 
            "Tài liệu chính thức", "Nguồn tài liệu", "Liên kết tài liệu", "Tài liệu cục bộ", "Ghi chú rà soát"
        ]
        
        # Use Streamlit dataframe with selection capability
        event = st.dataframe(
            df_display, 
            use_container_width=True, 
            hide_index=True,
            selection_mode="single-row",
            on_select="rerun"
        )
        
        selected_row_indices = event.get("selection", {}).get("rows", [])
        
        # Manage selected program state
        if selected_row_indices:
            row_idx = selected_row_indices[0]
            st.session_state.selected_program_id = int(df_p.iloc[row_idx]["id"])
        
    # --- PROGRAM DETAILS & CRUD FORM ---
    if st.session_state.selected_program_id is not None:
        prog = database.get_program_by_id(st.session_state.selected_program_id)
        
        if prog:
            st.markdown("---")
            st.subheader(f"📄 Chi tiết chương trình: {prog['name']} (ID: {prog['id']})")
            
            if not st.session_state.edit_mode:
                # View Details Mode
                col_d1, col_d2 = st.columns(2)
                with col_d1:
                    st.markdown(f"**Chương/Nhóm:** {prog['section']}")
                    st.markdown(f"**TT Chuyên ngành:** {prog['tt_cn'] or 'N/A'}")
                    st.markdown(f"**Đối tượng học viên:** {prog['audience'] or 'Chưa rõ'}")
                    st.markdown(f"**Thời lượng:** {prog['duration'] or 'Chưa rõ'}")
                    st.markdown(f"**Cấp độ:** {prog['level']}")
                with col_d2:
                    st.markdown(f"**Tài liệu chính thức:** `{prog['doc_status']}`")
                    st.markdown(f"**Nguồn tài liệu:** `{prog['doc_source']}`")
                    st.markdown(f"**Ghi chú rà soát:** {prog['review_note'] or 'Không có'}")
                    st.markdown(f"**Ghi chú chung:** {prog['note'] or 'Không có'}")
                    
                # Document View & Download Buttons
                st.markdown("<br><b>📁 Tài liệu liên kết (Online):</b>", unsafe_allow_html=True)
                doc_url = prog.get("document_url")
                if doc_url:
                    col_lnk1, col_lnk2 = st.columns([1, 1])
                    with col_lnk1:
                        st.link_button("🌐 Mở link tài liệu (Drive)", doc_url, type="primary", use_container_width=True)
                    with col_lnk2:
                        st.link_button("🔍 Tìm lại trong Google Drive", f"https://drive.google.com/drive/search?q={prog['name']}", use_container_width=True)
                else:
                    st.warning("⚠️ Chưa có liên kết tài liệu online (Drive).")
                    st.link_button("🔍 Tìm tài liệu trên Google Drive", f"https://drive.google.com/drive/search?q={prog['name']}", type="primary", use_container_width=True)
                    
                st.markdown("<br><b>💾 Tài liệu cục bộ (Local Upload):</b>", unsafe_allow_html=True)
                local_path = prog.get("local_file_path")
                if local_path and os.path.exists(local_path):
                    filename = os.path.basename(local_path)
                    # Support legacy format where filename starts with ID prefix (e.g., "123_")
                    prefix = f"{prog['id']}_"
                    display_filename = filename[len(prefix):] if filename.startswith(prefix) else filename
                    
                    col_file1, col_file2 = st.columns([2, 1])
                    with col_file1:
                        with open(local_path, "rb") as f:
                            st.download_button(
                                label=f"⬇️ Tải file: {display_filename}",
                                data=f,
                                file_name=display_filename,
                                mime="application/octet-stream",
                                type="primary",
                                use_container_width=True
                            )
                    with col_file2:
                        if st.button("🗑️ Xóa file cục bộ", use_container_width=True, key=f"del_local_{prog['id']}"):
                            try:
                                os.remove(local_path)
                                # Clean up program folder if it is empty
                                parent_dir = os.path.dirname(local_path)
                                if os.path.isdir(parent_dir) and not os.listdir(parent_dir):
                                    os.rmdir(parent_dir)
                            except Exception as e:
                                pass
                            prog["local_file_path"] = None
                            database.update_program(prog["id"], prog)
                            st.success("Đã xóa tài liệu cục bộ!")
                            st.rerun()
                else:
                    st.info("Chương trình này chưa có bản tải lên cục bộ.")
                    
                # Upload form
                uploaded_file = st.file_uploader(
                    "Tải lên chương trình chi tiết mới (PDF, Word, Excel, vv):",
                    type=["pdf", "docx", "xlsx", "doc", "xls", "txt"],
                    key=f"uploader_{prog['id']}"
                )
                if uploaded_file is not None:
                    # Sanitize folder name (remove characters invalid in Windows paths)
                    safe_folder_name = re.sub(r'[\\/*?:"<>|]', '_', prog['name']).strip()
                    # Combine ID and sanitized program name to create a unique subfolder
                    program_folder = f"{prog['id']}_{safe_folder_name}"
                    upload_dir = os.path.join("uploaded_documents", program_folder)
                    
                    if not os.path.exists(upload_dir):
                        os.makedirs(upload_dir)
                    
                    save_path = os.path.join(upload_dir, uploaded_file.name)
                    with open(save_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                        
                    # Update database
                    prog["local_file_path"] = save_path
                    prog["doc_status"] = "Có"
                    database.update_program(prog["id"], prog)
                    st.success("Tải lên tài liệu cục bộ thành công!")
                    st.rerun()
                
                st.markdown("<br>", unsafe_allow_html=True)
                    
                col_b1, col_b2, col_b3 = st.columns([1, 1, 4])
                with col_b1:
                    if st.button("✏️ Chỉnh sửa", use_container_width=True):
                        st.session_state.edit_mode = True
                        st.rerun()
                with col_b2:
                    if st.button("🗑️ Xóa", type="secondary", use_container_width=True):
                        if database.delete_program(prog['id']):
                            st.success(f"Đã xóa thành công chương trình ID: {prog['id']}")
                            st.session_state.selected_program_id = None
                            st.session_state.edit_mode = False
                            st.rerun()
                with col_b3:
                    if st.button("❌ Đóng chi tiết", use_container_width=True):
                        st.session_state.selected_program_id = None
                        st.session_state.edit_mode = False
                        st.rerun()
            else:
                # Edit Form Mode
                st.markdown("<div class='glass-card'>", unsafe_allow_html=True)
                st.markdown("##### ✏️ Form Chỉnh sửa thông tin")
                
                with st.form("edit_form"):
                    col_e1, col_e2 = st.columns(2)
                    with col_e1:
                        edit_name = st.text_input("Tên chương trình:", value=prog['name'])
                        edit_section = st.selectbox(
                            "Phân nhóm/Chương:", 
                            database.get_sections() + ["Khác"], 
                            index=(database.get_sections() + ["Khác"]).index(prog['section']) if prog['section'] in database.get_sections() else 0
                        )
                        edit_tt_cn = st.text_input("TT Chuyên ngành:", value=prog['tt_cn'] or "")
                        edit_audience = st.text_area("Đối tượng học viên:", value=prog['audience'] or "")
                        edit_duration = st.text_input("Thời lượng:", value=prog['duration'] or "")
                        
                    with col_e2:
                        edit_level = st.multiselect(
                            "Cấp độ đào tạo (Chọn nhiều):", 
                            ["Cơ bản", "Nâng cao", "Chuyên sâu"],
                            default=[lvl.strip() for lvl in prog['level'].split(",") if lvl.strip() in ["Cơ bản", "Nâng cao", "Chuyên sâu"]]
                        )
                        edit_doc_status = st.selectbox(
                            "Tài liệu chính thức:", 
                            ["Có", "Thiếu", "Chưa rõ"],
                            index=["Có", "Thiếu", "Chưa rõ"].index(prog['doc_status']) if prog['doc_status'] in ["Có", "Thiếu", "Chưa rõ"] else 2
                        )
                        edit_doc_source = st.selectbox(
                            "Nguồn tài liệu:", 
                            ["Không phải của BVBM ban hành", "Của BVBM ban hành", "Thiếu", "Của BVBM và nguồn khác", "Chưa rõ"],
                            index=["Không phải của BVBM ban hành", "Của BVBM ban hành", "Thiếu", "Của BVBM và nguồn khác", "Chưa rõ"].index(prog['doc_source']) if prog['doc_source'] in ["Không phải của BVBM ban hành", "Của BVBM ban hành", "Thiếu", "Của BVBM và nguồn khác", "Chưa rõ"] else 4
                        )
                        edit_review_note = st.text_area("Ghi chú rà soát tài liệu:", value=prog['review_note'] or "")
                        edit_note = st.text_area("Ghi chú chung:", value=prog['note'] or "")
                        edit_document_url = st.text_input("Liên kết tài liệu (URL):", value=prog.get("document_url") or "")
                        
                    submit_btn = st.form_submit_button("💾 Lưu thay đổi")
                    
                    if submit_btn:
                        level_str = ", ".join(edit_level) if edit_level else "Khác"
                        updated_data = {
                            "section": edit_section,
                            "tt_cn": edit_tt_cn if edit_tt_cn else None,
                            "name": edit_name,
                            "audience": edit_audience if edit_audience else None,
                            "duration": edit_duration if edit_duration else None,
                            "level": level_str,
                            "note": edit_note if edit_note else None,
                            "doc_status": edit_doc_status,
                            "doc_source": edit_doc_source,
                            "review_note": edit_review_note if edit_review_note else None,
                            "document_url": edit_document_url if edit_document_url else None,
                            "local_file_path": prog.get("local_file_path")
                        }
                        
                        if database.update_program(prog['id'], updated_data):
                            st.success("Cập nhật thành công!")
                            st.session_state.edit_mode = False
                            st.rerun()
                        else:
                            st.error("Cập nhật thất bại. Vui lòng kiểm tra lại.")
                            
                if st.button("↩️ Hủy chỉnh sửa"):
                    st.session_state.edit_mode = False
                    st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)
                
    # --- ADD NEW PROGRAM FORM ---
    st.markdown("---")
    with st.expander("🆕 Thêm Chương trình đào tạo mới"):
        with st.form("add_new_program_form"):
            col_a1, col_a2 = st.columns(2)
            with col_a1:
                new_name = st.text_input("Tên chương trình đào tạo (*):")
                new_section = st.selectbox(
                    "Chọn phân nhóm chuyên khoa:",
                    database.get_sections() + ["Khác"]
                )
                new_tt_cn = st.text_input("Số thứ tự chuyên ngành (TT CN):")
                new_audience = st.text_area("Đối tượng học viên tham gia:")
                new_duration = st.text_input("Thời lượng đào tạo (ví dụ: '9 tháng', '3 tháng', '40 tiết'):")
            with col_a2:
                new_levels = st.multiselect(
                    "Cấp độ đào tạo:",
                    ["Cơ bản", "Nâng cao", "Chuyên sâu"]
                )
                new_doc_status = st.selectbox(
                    "Tình trạng tài liệu chính thức:",
                    ["Có", "Thiếu", "Chưa rõ"],
                    index=2
                )
                new_doc_source = st.selectbox(
                    "Nguồn gốc ban hành tài liệu:",
                    ["Không phải của BVBM ban hành", "Của BVBM ban hành", "Thiếu", "Của BVBM và nguồn khác", "Chưa rõ"],
                    index=4
                )
                new_review_note = st.text_area("Ghi chú rà soát tài liệu:")
                new_note = st.text_area("Ghi chú chung:")
                new_document_url = st.text_input("Liên kết tài liệu (URL):")
                
            add_submit = st.form_submit_button("➕ Thêm chương trình")
            
            if add_submit:
                if not new_name:
                    st.error("Tên chương trình là bắt buộc!")
                else:
                    level_str = ", ".join(new_levels) if new_levels else "Khác"
                    new_prog_data = {
                        "section": new_section,
                        "tt_cn": new_tt_cn if new_tt_cn else None,
                        "name": new_name,
                        "audience": new_audience if new_audience else None,
                        "duration": new_duration if new_duration else None,
                        "level": level_str,
                        "note": new_note if new_note else None,
                        "doc_status": new_doc_status,
                        "doc_source": new_doc_source,
                        "review_note": new_review_note if new_review_note else None,
                        "document_url": new_document_url if new_document_url else None,
                        "local_file_path": None
                    }
                    new_id = database.add_program(new_prog_data)
                    st.success(f"Thêm thành công chương trình mới với ID/TT: {new_id}!")
                    st.rerun()

elif page == "💬 Trợ lý AI thông minh":
    st.subheader("💬 Trợ lý AI Đào tạo Y khoa Bạch Mai")
    
    # Notice about current mode
    if is_ai_active:
        st.info("🤖 **Trợ lý AI Gemini đang hoạt động.** Bạn có thể hỏi đáp tự nhiên để truy vấn cơ sở dữ liệu hoặc yêu cầu trợ giúp phân tích.")
    else:
        st.warning("⚠️ **Đang chạy ở chế độ Tìm kiếm nội bộ (Local Search Mode).** "
                   "AI Chatbot đầy đủ yêu cầu Gemini API Key. Bạn vẫn có thể thực hiện tìm kiếm từ khóa cơ bản hoặc xem thống kê dữ liệu. "
                   "Cung cấp API Key tại sidebar để trải nghiệm Trợ lý AI đầy đủ.")
                   
    # Clear chat history button
    if st.button("🧹 Xóa lịch sử trò chuyện"):
        st.session_state.chat_history = []
        st.rerun()
        
    # Render chat messages from history
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if "sql" in message:
                with st.expander("🛠️ Chi tiết truy vấn SQL"):
                    st.code(message["sql"], language="sql")
            if "results_preview" in message:
                with st.expander("📊 Xem bảng dữ liệu kết quả"):
                    st.dataframe(pd.DataFrame(message["results_preview"]), use_container_width=True, hide_index=True)
                    
    # User Input
    if user_prompt := st.chat_input("Hỏi trợ lý AI (ví dụ: 'Tìm các chương trình cho bác sĩ nhi khoa', 'Thống kê số lượng tài liệu còn thiếu')..."):
        # Add to history
        st.session_state.chat_history.append({"role": "user", "content": user_prompt})
        with st.chat_message("user"):
            st.markdown(user_prompt)
            
        with st.chat_message("assistant"):
            response_placeholder = st.empty()
            
            if is_ai_active:
                # LLM Mode
                with st.spinner("Trợ lý AI đang suy nghĩ..."):
                    # Call AI to generate SQL or answer directly
                    is_sql, ai_response = ai_agent.generate_sql_or_response(
                        api_key=api_key_input,
                        user_message=user_prompt,
                        chat_history=st.session_state.chat_history[:-1] # Exclude new message
                    )
                    
                    if is_sql:
                        # Display SQL query
                        st.markdown("*(Đang truy vấn cơ sở dữ liệu...)*")
                        sql_query = ai_response
                        
                        # Execute query
                        query_results = database.execute_query(sql_query)
                        
                        if "error" in query_results:
                            # Let LLM know about the error and try to explain it
                            error_msg = query_results["error"]
                            fallback_msg = f"Lỗi SQL: {error_msg}. AI đang cố giải thích hoặc sửa lỗi..."
                            response_placeholder.error(fallback_msg)
                            
                            # Save simple fallback text response
                            final_answer = f"Tôi đã cố gắng truy vấn cơ sở dữ liệu bằng câu lệnh: \n`{sql_query}`\n\nNhưng gặp lỗi hệ thống: *{error_msg}*. Vui lòng đặt câu hỏi rõ ràng hơn để tôi trợ giúp."
                            response_placeholder.markdown(final_answer)
                            st.session_state.chat_history.append({
                                "role": "assistant",
                                "content": final_answer,
                                "sql": sql_query
                            })
                        else:
                            # Show SQL details
                            with st.expander("🛠️ Chi tiết truy vấn SQL"):
                                st.code(sql_query, language="sql")
                                
                            # Show results preview table
                            count = query_results["count"]
                            data = query_results["data"]
                            
                            with st.expander(f"📊 Xem bảng dữ liệu kết quả ({count} dòng)"):
                                st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
                                
                            # Call AI again to generate natural language explanation
                            with st.spinner("Đang tổng hợp câu trả lời..."):
                                final_answer = ai_agent.generate_final_response(
                                    api_key=api_key_input,
                                    user_message=user_prompt,
                                    sql_query=sql_query,
                                    query_results=data,
                                    chat_history=st.session_state.chat_history[:-1]
                                )
                                response_placeholder.markdown(final_answer)
                                
                                st.session_state.chat_history.append({
                                    "role": "assistant",
                                    "content": final_answer,
                                    "sql": sql_query,
                                    "results_preview": data[:15] # Store first 15 rows for session storage
                                })
                    else:
                        # Direct response
                        response_placeholder.markdown(ai_response)
                        st.session_state.chat_history.append({"role": "assistant", "content": ai_response})
            else:
                # Fallback Keyword Local Search Mode
                with st.spinner("Đang tìm kiếm dữ liệu..."):
                    local_response = ai_agent.run_local_fallback_search(user_prompt)
                    response_placeholder.markdown(local_response)
                    st.session_state.chat_history.append({"role": "assistant", "content": local_response})
                    
        st.rerun()
