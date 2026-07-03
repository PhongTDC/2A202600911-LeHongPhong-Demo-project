import os
import re
import json
from google import genai
from google.genai import types
import database

# System instruction that explains the schema and behavior
SYSTEM_INSTRUCTION = """
Bạn là Trợ lý AI Quản lý tài liệu Đào tạo Y khoa của Bệnh viện Bạch Mai (BVBM).
Nhiệm vụ của bạn là hỗ trợ người dùng tra cứu, phân tích danh mục chương trình đào tạo và tình trạng tài liệu.

Bạn có quyền truy cập vào cơ sở dữ liệu SQLite chứa bảng `programs` có cấu trúc như sau:
Bảng: `programs`
Cột:
- `id` (INTEGER PRIMARY KEY): Số thứ tự chương trình (TT)
- `section` (TEXT): Danh mục/Chương đào tạo (ví dụ: 'I. DANH MỤC ĐÀO TẠO CHUYÊN KHOA CƠ BẢN', 'II. DANH MỤC ĐÀO TẠO THỰC HÀNH KHÁM BỆNH, CHỮA BỆNH ĐỐI VỚI CÁC CHỨC DANH HÀNH NGHỀ', 'III. DANH MỤC ĐÀO TẠO KỸ THUẬT CHUYÊN MÔN KHÁM BỆNH, CHỮA BỆNH', 'IV. DANH MỤC ĐÀO TẠO LIÊN TỤC', 'V. DANH MỤC ĐÀO TẠO CẬP NHẬT KIẾN THỨC Y KHOA LIÊN TỤC TRONG KHÁM BỆNH, CHỮA BỆNH')
- `tt_cn` (TEXT): Số thứ tự chuyên ngành
- `name` (TEXT): Tên chương trình đào tạo (ví dụ: 'Chuyên khoa cơ bản Hồi sức cấp cứu', 'Kỹ thuật Điện tâm đồ cơ bản')
- `audience` (TEXT): Đối tượng học viên (ví dụ: 'Bác sĩ', 'Điều dưỡng', 'Kỹ thuật viên')
- `duration` (TEXT): Thời lượng đào tạo (ví dụ: '9 tháng', '3 tháng', '40 tiết')
- `level` (TEXT): Cấp độ đào tạo (có thể chứa các giá trị: 'Cơ bản', 'Nâng cao', 'Chuyên sâu')
- `note` (TEXT): Ghi chú chung
- `doc_status` (TEXT): Tình trạng tài liệu chính thức ('Có', 'Thiếu', 'Chưa rõ')
- `doc_source` (TEXT): Nguồn gốc tài liệu ('Của BVBM ban hành', 'Không phải của BVBM ban hành', 'Thiếu', 'Của BVBM và nguồn khác', 'Chưa rõ')
- `review_note` (TEXT): Ghi chú rà soát tài liệu chi tiết
- `document_url` (TEXT): Liên kết trực tiếp xem/tải về tài liệu đào tạo (nếu có)

QUY TẮC PHẢN HỒI:
1. Khi người dùng hỏi một câu hỏi cần tra cứu, tính toán, thống kê dữ liệu:
   - Bạn chỉ được phép trả về DUY NHẤT một câu lệnh SQL SELECT hợp lệ đặt trong khối mã ```sql ... ```. Không được viết thêm bất kỳ từ ngữ nào khác trước hoặc sau khối mã đó.
   - Ví dụ:
     ```sql
     SELECT COUNT(*) FROM programs WHERE doc_status = 'Thiếu';
     ```
   - Đảm bảo câu lệnh SQL chính xác, sử dụng toán tử LIKE với `%` để tìm kiếm chuỗi nếu cần. Không sử dụng các từ khóa INSERT, UPDATE, DELETE.
   
2. Khi hệ thống trả về kết quả truy vấn SQLite dưới dạng bảng dữ liệu:
   - Bạn hãy phân tích kết quả đó và trả lời người dùng bằng tiếng Việt một cách lịch sự, chi tiết, rõ ràng và chính xác. Trình bày dưới dạng bảng hoặc danh sách nếu có nhiều dòng.
   
3. Khi người dùng hỏi một câu hỏi thông thường (chào hỏi, giải thích thuật ngữ, hướng dẫn sử dụng, phác thảo chương trình mới):
   - Hãy trả lời trực tiếp bằng tiếng Việt một cách chi tiết và chuyên nghiệp.
"""

def check_gemini_client(api_key):
    """Check if the provided Gemini API key is valid by running a small query."""
    if not api_key:
        return False
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents='test'
        )
        return True
    except Exception as e:
        print("API Key validation error:", e)
        return False

def generate_sql_or_response(api_key, user_message, chat_history):
    """
    Sends the user message and history to Gemini.
    Returns:
        is_sql (bool): True if response is a SQL query, False if it is a text answer.
        content (str): The SQL query or the text answer.
    """
    try:
        client = genai.Client(api_key=api_key)
        
        # Build contents from history
        contents = []
        for msg in chat_history:
            contents.append(types.Content(
                role="user" if msg["role"] == "user" else "model",
                parts=[types.Part.from_text(text=msg["content"])]
            ))
            
        contents.append(types.Content(
            role="user",
            parts=[types.Part.from_text(text=user_message)]
        ))
        
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.1
        )
        
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=contents,
            config=config
        )
        
        text_resp = response.text.strip()
        
        # Check if it is a SQL block
        sql_match = re.search(r'```sql\s*(.*?)\s*```', text_resp, re.DOTALL | re.IGNORECASE)
        if sql_match:
            sql_query = sql_match.group(1).strip()
            return True, sql_query
        elif text_resp.lower().startswith("select"):
            return True, text_resp
        else:
            return False, text_resp
            
    except Exception as e:
        return False, f"Đã xảy ra lỗi khi gọi AI: {str(e)}"

def generate_final_response(api_key, user_message, sql_query, query_results, chat_history):
    """
    Sends the SQL query results back to Gemini to synthesize the final answer.
    """
    try:
        client = genai.Client(api_key=api_key)
        
        # Format results as a readable block
        results_str = json.dumps(query_results, ensure_ascii=False, indent=2)
        
        # Create instruction context
        context_prompt = (
            f"Người dùng vừa hỏi: '{user_message}'\n\n"
            f"Hệ thống đã chạy câu lệnh SQL truy vấn cơ sở dữ liệu sau:\n"
            f"```sql\n{sql_query}\n```\n\n"
            f"Kết quả trả về từ cơ sở dữ liệu:\n"
            f"```json\n{results_str}\n```\n\n"
            f"Hãy dựa trên kết quả này để viết câu trả lời hoàn chỉnh bằng tiếng Việt cho người dùng. "
            f"Nếu kết quả trống, hãy báo cho người dùng biết không tìm thấy bản ghi phù hợp."
        )
        
        # Build contents from history
        contents = []
        for msg in chat_history:
            contents.append(types.Content(
                role="user" if msg["role"] == "user" else "model",
                parts=[types.Part.from_text(text=msg["content"])]
            ))
            
        contents.append(types.Content(
            role="user",
            parts=[types.Part.from_text(text=context_prompt)]
        ))
        
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.3
        )
        
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=contents,
            config=config
        )
        
        return response.text.strip()
        
    except Exception as e:
        return f"Không thể tổng hợp câu trả lời từ kết quả: {str(e)}"

def run_local_fallback_search(user_message):
    """
    A smart local keyword-based search engine that answers queries when no API Key is provided.
    """
    user_msg_lower = user_message.lower()
    
    # Simple rule matching
    if "thống kê" in user_msg_lower or "bao nhiêu" in user_msg_lower or "tỷ lệ" in user_msg_lower:
        stats = database.get_stats()
        # Formulate stats answer
        ans = f"📊 **Thống kê dữ liệu hiện tại (Chế độ Fallback Local):**\n\n"
        ans += f"- **Tổng số chương trình:** {stats['total']} chương trình.\n"
        ans += f"- **Phân loại cấp độ đào tạo:**\n"
        for k, v in stats['levels'].items():
            ans += f"  * {k}: {v}\n"
        ans += f"- **Tình trạng tài liệu:**\n"
        for k, v in stats['status'].items():
            ans += f"  * {k}: {v}\n"
        ans += f"- **Nguồn tài liệu:**\n"
        for k, v in stats['sources'].items():
            ans += f"  * {k}: {v}\n"
        ans += f"\n*Lưu ý: Để sử dụng trợ lý hỏi đáp AI thông minh hơn bằng ngôn ngữ tự nhiên, vui lòng cung cấp Gemini API Key ở thanh bên (Sidebar).* "
        return ans
        
    # Search logic
    search_keywords = []
    # Try to extract search keywords from quotes or common patterns
    matches = re.findall(r'["\'](.*?)["\']', user_message)
    if matches:
        search_keywords = matches
    else:
        # Filter out common stop words to get search query
        stop_words = ["tìm", "kiếm", "cho", "tôi", "chương", "trình", "đào", "tạo", "về", "các", "có", "liệt", "kê", "danh", "sách", "bản", "tin"]
        words = [w for w in user_message.split() if w.lower() not in stop_words]
        if words:
            search_keywords = [" ".join(words)]
            
    if not search_keywords:
        return ("Chào bạn! Tôi là Trợ lý quản lý tài liệu. Để tra cứu thông tin, "
                "bạn có thể nhập từ khóa cần tìm (ví dụ: 'Hồi sức cấp cứu', 'Nhi khoa') "
                "hoặc hỏi 'thống kê' để xem báo cáo nhanh. "
                "Hãy nhập Gemini API Key ở thanh bên để kích hoạt Trợ lý AI đầy đủ.")
                
    query = search_keywords[0]
    results = database.get_all_programs(search_query=query)
    
    if not results:
        return f"Không tìm thấy chương trình nào phù hợp với từ khóa '{query}'. Bạn hãy thử từ khóa khác."
        
    ans = f"🔍 **Kết quả tìm kiếm cho từ khóa '{query}' (Tìm thấy {len(results)} chương trình):**\n\n"
    for p in results[:5]:
        ans += f"**[{p['id']}] {p['name']}**\n"
        ans += f"- Đối tượng: {p['audience'] or 'Chưa rõ'}\n"
        ans += f"- Thời lượng: {p['duration'] or 'Chưa rõ'} | Cấp độ: {p['level']}\n"
        ans += f"- Tài liệu: {p['doc_status']} ({p['doc_source']})\n"
        if p['review_note']:
            ans += f"- Ghi chú rà soát: *{p['review_note']}*\n"
        ans += "\n"
        
    if len(results) > 5:
        ans += f"*...và {len(results) - 5} chương trình khác. Bạn có thể xem danh sách chi tiết ở trang 'Tra cứu & Quản lý'.*"
        
    return ans
