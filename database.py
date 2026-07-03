import sqlite3
import pandas as pd
import os
import re
import openpyxl

DB_PATH = "documents.db"
EXCEL_PATH = "Danh mục 2026 - Kèm Rà soát tài liệu.xlsx"

def get_connection():
    """Get a database connection with row factory enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(force_rebuild=False):
    """Initialize SQLite database and import data from Excel if DB doesn't exist."""
    db_exists = os.path.exists(DB_PATH)
    
    if db_exists and not force_rebuild:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(programs)")
        columns = [col[1] for col in cursor.fetchall()]
        mutated = False
        if "document_url" not in columns:
            cursor.execute("ALTER TABLE programs ADD COLUMN document_url TEXT")
            mutated = True
        if "local_file_path" not in columns:
            cursor.execute("ALTER TABLE programs ADD COLUMN local_file_path TEXT")
            mutated = True
        if mutated:
            conn.commit()
        conn.close()
        return True
        
    conn = get_connection()
    cursor = conn.cursor()
    
    if force_rebuild:
        cursor.execute("DROP TABLE IF EXISTS programs")
        
    # Create main programs table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS programs (
            id INTEGER PRIMARY KEY,
            section TEXT NOT NULL,
            tt_cn TEXT,
            name TEXT NOT NULL,
            audience TEXT,
            duration TEXT,
            level TEXT,
            note TEXT,
            doc_status TEXT DEFAULT 'Chưa rõ',
            doc_source TEXT DEFAULT 'Chưa rõ',
            review_note TEXT,
            document_url TEXT,
            local_file_path TEXT
        )
    """)
    
    # Create indexes for search optimization
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_section ON programs(section)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_level ON programs(level)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_doc_status ON programs(doc_status)")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_name ON programs(name)")
    
    conn.commit()
    conn.close()
    
    # Import Excel data if excel file exists
    if os.path.exists(EXCEL_PATH):
        return import_from_excel()
    return False

def clean_val(val):
    if pd.isna(val):
        return None
    val_str = str(val).strip()
    if val_str.lower() in ["nan", "none", "null", ""]:
        return None
    return val_str

def import_from_excel():
    """Parse Excel data and insert it into the SQLite table."""
    try:
        xl = pd.ExcelFile(EXCEL_PATH)
        sheet_name = "Danh mục 2026 (rà soát tài liệu"
        
        # If the preferred sheet isn't found, fallback to the first sheet
        if sheet_name not in xl.sheet_names:
            sheet_name = xl.sheet_names[0]
            
        df = pd.read_excel(EXCEL_PATH, sheet_name=sheet_name, header=None)
        
        programs_to_insert = []
        current_section = "Khác"
        
        for i, row in df.iterrows():
            if i < 6:
                continue
            
            row_vals = row.tolist()
            first_val = clean_val(row_vals[0])
            
            # Check for section header
            if first_val and re.match(r'^(I|II|III|IV|V|VI|VII|VIII)\.', first_val):
                current_section = first_val
                continue
                
            tt = first_val
            if not tt:
                continue
                
            is_num = False
            try:
                float(tt)
                is_num = True
            except ValueError:
                pass
                
            if not is_num:
                continue
                
            tt_val = int(float(tt))
            tt_cn = clean_val(row_vals[1])
            name = clean_val(row_vals[2])
            
            # Skip if name is completely empty
            if not name:
                continue
                
            audience = clean_val(row_vals[3])
            duration = clean_val(row_vals[4])
            
            # Level parsing
            level_co_ban = clean_val(row_vals[5])
            level_nang_cao = clean_val(row_vals[6])
            level_chuyen_sau = clean_val(row_vals[7])
            
            levels = []
            if level_co_ban and level_co_ban.lower() == 'x':
                levels.append("Cơ bản")
            if level_nang_cao and level_nang_cao.lower() == 'x':
                levels.append("Nâng cao")
            if level_chuyen_sau and level_chuyen_sau.lower() == 'x':
                levels.append("Chuyên sâu")
                
            level = ", ".join(levels) if levels else "Khác"
            
            note = clean_val(row_vals[8])
            
            # Use defaults or parse columns for audit if they exist
            doc_status = "Chưa rõ"
            doc_source = "Chưa rõ"
            review_note = None
            
            if len(row_vals) > 9:
                doc_status = clean_val(row_vals[9]) or "Chưa rõ"
            if len(row_vals) > 10:
                doc_source = clean_val(row_vals[10]) or "Chưa rõ"
            if len(row_vals) > 11:
                review_note = clean_val(row_vals[11])
                
            programs_to_insert.append((
                tt_val,
                current_section,
                tt_cn,
                name,
                audience,
                duration,
                level,
                note,
                doc_status,
                doc_source,
                review_note
            ))
            
        # Write to SQLite
        conn = get_connection()
        cursor = conn.cursor()
        
        # Clear existing data to avoid duplicates during import
        cursor.execute("DELETE FROM programs")
        
        cursor.executemany("""
            INSERT INTO programs (id, section, tt_cn, name, audience, duration, level, note, doc_status, doc_source, review_note, document_url, local_file_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL)
        """, programs_to_insert)
        
        conn.commit()
        conn.close()
        print(f"Successfully imported {len(programs_to_insert)} programs into SQLite database.")
        return True
    except Exception as e:
        print(f"Error importing from Excel: {e}")
        return False

def get_stats():
    """Retrieve key performance metrics from the database."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Total programs
    cursor.execute("SELECT COUNT(*) FROM programs")
    total = cursor.fetchone()[0]
    
    # Levels stats
    cursor.execute("SELECT level, COUNT(*) FROM programs GROUP BY level")
    levels = {row[0]: row[1] for row in cursor.fetchall()}
    
    # Doc status stats
    cursor.execute("SELECT doc_status, COUNT(*) FROM programs GROUP BY doc_status")
    status = {row[0]: row[1] for row in cursor.fetchall()}
    
    # Doc source stats
    cursor.execute("SELECT doc_source, COUNT(*) FROM programs GROUP BY doc_source")
    sources = {row[0]: row[1] for row in cursor.fetchall()}
    
    # Section stats
    cursor.execute("SELECT section, COUNT(*) FROM programs GROUP BY section")
    sections = {row[0]: row[1] for row in cursor.fetchall()}
    
    conn.close()
    
    return {
        "total": total,
        "levels": levels,
        "status": status,
        "sources": sources,
        "sections": sections
    }

def get_all_programs(search_query="", section_filter=None, level_filter=None, status_filter=None, source_filter=None):
    """Retrieve programs with search query and filters applied."""
    conn = get_connection()
    cursor = conn.cursor()
    
    sql = "SELECT * FROM programs WHERE 1=1"
    params = []
    
    if search_query:
        sql += " AND (name LIKE ? OR audience LIKE ? OR note LIKE ? OR review_note LIKE ?)"
        q = f"%{search_query}%"
        params.extend([q, q, q, q])
        
    if section_filter:
        sql += " AND section = ?"
        params.append(section_filter)
        
    if level_filter:
        sql += " AND level LIKE ?"
        params.append(f"%{level_filter}%")
        
    if status_filter:
        sql += " AND doc_status = ?"
        params.append(status_filter)
        
    if source_filter:
        sql += " AND doc_source = ?"
        params.append(source_filter)
        
    sql += " ORDER BY id ASC"
    
    cursor.execute(sql, params)
    rows = cursor.fetchall()
    
    # Convert sqlite3.Row to dict
    programs = [dict(row) for row in rows]
    conn.close()
    return programs

def get_sections():
    """Get list of all unique sections."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT section FROM programs ORDER BY section")
    sections = [row[0] for row in cursor.fetchall()]
    conn.close()
    return sections

def get_program_by_id(program_id):
    """Retrieve a single program by its ID."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM programs WHERE id = ?", (program_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None

def add_program(data):
    """Add a new program to the database."""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Get the next ID (since it's user-controlled/TT but we want it unique)
    cursor.execute("SELECT MAX(id) FROM programs")
    max_id = cursor.fetchone()[0] or 0
    next_id = max_id + 1
    
    cursor.execute("""
        INSERT INTO programs (id, section, tt_cn, name, audience, duration, level, note, doc_status, doc_source, review_note, document_url, local_file_path)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        next_id,
        data.get("section", "Khác"),
        data.get("tt_cn"),
        data.get("name"),
        data.get("audience"),
        data.get("duration"),
        data.get("level"),
        data.get("note"),
        data.get("doc_status", "Chưa rõ"),
        data.get("doc_source", "Chưa rõ"),
        data.get("review_note"),
        data.get("document_url"),
        data.get("local_file_path")
    ))
    
    conn.commit()
    conn.close()
    return next_id

def update_program(program_id, data):
    """Update an existing program's fields."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        UPDATE programs
        SET section = ?,
            tt_cn = ?,
            name = ?,
            audience = ?,
            duration = ?,
            level = ?,
            note = ?,
            doc_status = ?,
            doc_source = ?,
            review_note = ?,
            document_url = ?,
            local_file_path = ?
        WHERE id = ?
    """, (
        data.get("section"),
        data.get("tt_cn"),
        data.get("name"),
        data.get("audience"),
        data.get("duration"),
        data.get("level"),
        data.get("note"),
        data.get("doc_status"),
        data.get("doc_source"),
        data.get("review_note"),
        data.get("document_url"),
        data.get("local_file_path"),
        program_id
    ))
    
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return success

def delete_program(program_id):
    """Delete a program from the database."""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("DELETE FROM programs WHERE id = ?", (program_id,))
    success = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return success

def execute_query(sql_query):
    """Execute a read-only SELECT query against the database (for Text-to-SQL)."""
    # Verify that the query is indeed a read-only SELECT
    clean_query = sql_query.strip().lower()
    if not clean_query.startswith("select"):
        raise ValueError("Chỉ cho phép thực thi truy vấn đọc dữ liệu (SELECT).")
        
    forbidden_keywords = ["insert", "update", "delete", "drop", "create", "alter", "replace", "truncate"]
    for keyword in forbidden_keywords:
        pattern = r'\b' + re.escape(keyword) + r'\b'
        if re.search(pattern, clean_query):
            raise ValueError(f"Không được phép sử dụng từ khóa thay đổi dữ liệu: '{keyword}'")
            
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(sql_query)
        rows = cursor.fetchall()
        columns = [description[0] for description in cursor.description]
        results = [dict(row) for row in rows]
        return {"columns": columns, "data": results, "count": len(results)}
    except Exception as e:
        return {"error": str(e)}
    finally:
        conn.close()

def export_to_excel(output_path):
    """Export the current database contents to an Excel workbook mirroring the original structure."""
    try:
        programs = get_all_programs()
        
        wb = openpyxl.Workbook()
        
        # Sheet 2 (full columns)
        ws2 = wb.active
        ws2.title = "Danh mục 2026 (rà soát tài liệu"
        
        # Sheet 1 (standard columns)
        ws1 = wb.create_sheet(title="Danh mục 2026")
        
        # Apply title block for both sheets
        for ws in [ws1, ws2]:
            ws.cell(row=1, column=1, value="DANH MỤC CHƯƠNG TRÌNH ĐÀO TẠO 2026")
            ws.cell(row=2, column=1, value="(Ban hành kèm theo Quyết định số:         /QĐ-BM ngày      /      /2026 của Bệnh viện Bạch Mai) ")
            ws.cell(row=1, column=11, value="CT đào tạo Viện ĐT-NCYD").hyperlink = "https://drive.google.com/drive/folders/1DuaJG-kEKbQ7nXKQ27K-hDSB_TQ1i39N?usp=sharing"
            
            # Setup headers (Row 5 and 6)
            ws.cell(row=5, column=1, value="TT")
            ws.cell(row=5, column=2, value="TT CN")
            ws.cell(row=5, column=3, value="Tên chương trình")
            ws.cell(row=5, column=4, value="Đối tượng")
            ws.cell(row=5, column=5, value="Thời lượng")
            ws.cell(row=5, column=6, value="Cấp độ đào tạo")
            ws.cell(row=6, column=6, value="Cơ bản")
            ws.cell(row=6, column=7, value="Nâng cao")
            ws.cell(row=6, column=8, value="Chuyên sâu")
            ws.cell(row=5, column=9, value="Ghi chú")
            
        # Add sheet-specific headers
        ws1.cell(row=5, column=10, value="Liên kết tài liệu")
        ws2.cell(row=5, column=10, value="Tài liệu chính thức")
        ws2.cell(row=5, column=11, value="Nguồn tài liệu")
        ws2.cell(row=5, column=12, value="Ghi chú rà soát")
        ws2.cell(row=5, column=13, value="Liên kết tài liệu")
        ws2.cell(row=5, column=14, value="Đường dẫn file cục bộ")
        
        # Populate data
        current_row1 = 7
        current_row2 = 7
        
        import collections
        programs_by_section = collections.defaultdict(list)
        for p in programs:
            programs_by_section[p["section"]].append(p)
            
        sections = sorted(list(programs_by_section.keys()))
        
        for section in sections:
            ws1.cell(row=current_row1, column=1, value=section)
            current_row1 += 1
            
            ws2.cell(row=current_row2, column=1, value=section)
            current_row2 += 1
            
            for p in programs_by_section[section]:
                ws1.cell(row=current_row1, column=1, value=p["id"])
                ws1.cell(row=current_row1, column=2, value=p["tt_cn"])
                ws1.cell(row=current_row1, column=3, value=p["name"])
                ws1.cell(row=current_row1, column=4, value=p["audience"])
                ws1.cell(row=current_row1, column=5, value=p["duration"])
                
                ws1.cell(row=current_row1, column=6, value="x" if "Cơ bản" in p["level"] else "")
                ws1.cell(row=current_row1, column=7, value="x" if "Nâng cao" in p["level"] else "")
                ws1.cell(row=current_row1, column=8, value="x" if "Chuyên sâu" in p["level"] else "")
                
                ws1.cell(row=current_row1, column=9, value=p["note"])
                doc_link1 = p.get("document_url")
                if doc_link1:
                    cell_link = ws1.cell(row=current_row1, column=10, value="Xem tài liệu")
                    cell_link.hyperlink = doc_link1
                    cell_link.font = openpyxl.styles.Font(color="0000FF", underline="single")
                else:
                    ws1.cell(row=current_row1, column=10, value="")
                current_row1 += 1
                
                ws2.cell(row=current_row2, column=1, value=p["id"])
                ws2.cell(row=current_row2, column=2, value=p["tt_cn"])
                ws2.cell(row=current_row2, column=3, value=p["name"])
                ws2.cell(row=current_row2, column=4, value=p["audience"])
                ws2.cell(row=current_row2, column=5, value=p["duration"])
                
                ws2.cell(row=current_row2, column=6, value="x" if "Cơ bản" in p["level"] else "")
                ws2.cell(row=current_row2, column=7, value="x" if "Nâng cao" in p["level"] else "")
                ws2.cell(row=current_row2, column=8, value="x" if "Chuyên sâu" in p["level"] else "")
                
                ws2.cell(row=current_row2, column=9, value=p["note"])
                ws2.cell(row=current_row2, column=10, value=p["doc_status"])
                ws2.cell(row=current_row2, column=11, value=p["doc_source"])
                ws2.cell(row=current_row2, column=12, value=p["review_note"])
                
                doc_link2 = p.get("document_url")
                if doc_link2:
                    cell_link2 = ws2.cell(row=current_row2, column=13, value="Xem tài liệu")
                    cell_link2.hyperlink = doc_link2
                    cell_link2.font = openpyxl.styles.Font(color="0000FF", underline="single")
                else:
                    ws2.cell(row=current_row2, column=13, value="")
                ws2.cell(row=current_row2, column=14, value=p.get("local_file_path") or "")
                current_row2 += 1
                
        wb.save(output_path)
        return True
    except Exception as e:
        print(f"Error exporting to Excel: {e}")
        return False
