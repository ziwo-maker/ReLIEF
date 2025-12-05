import os
import pdfplumber

def count_words_in_pdf(pdf_path):
    try:
        with pdfplumber.open(pdf_path) as pdf:
            text = ''
            for page in pdf.pages:
                text += page.extract_text() or ''
            return len(text), text.strip()
    except Exception as e:
        print(f"Error processing {pdf_path}: {str(e)}")
        return 0, ''

def find_max_word_count():
    max_words = 0
    max_file = None
    legal_dir = "法律条文"
    processed_dirs = set()
    
    for root, dirs, files in os.walk(legal_dir):
        # 如果当前目录的父目录已经处理过，则跳过
        parent_dir = os.path.dirname(root)
        if parent_dir in processed_dirs:
            continue
            
        # 找到当前目录中的第一个PDF文件
        pdf_found = False
        for file in files:
            if file.endswith('.pdf'):
                pdf_path = os.path.join(root, file)
                word_count, _ = count_words_in_pdf(pdf_path)
                if word_count > max_words:
                    max_words = word_count
                    max_file = pdf_path
                    
                # 标记当前目录已处理
                processed_dirs.add(root)
                pdf_found = True
                break  # 只处理当前目录的第一个PDF

    
    if max_file:
        print(f"\n字数最多的文件是: {max_file}")
        print(f"总字数: {max_words}")

if __name__ == "__main__":
    find_max_word_count()
