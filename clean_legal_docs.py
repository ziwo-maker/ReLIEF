import os
import shutil

def clean_legal_documents(root_dir):
    # 遍历根目录下的所有子目录
    for dirpath, dirnames, filenames in os.walk(root_dir):
        # 跳过非数字开头的目录
        if os.path.basename(dirpath).split('_')[0].isdigit() or os.path.basename(dirpath).split('-')[0].isdigit():
            # 获取所有PDF文件
            pdf_files = [f for f in filenames if f.endswith('.pdf')]
            
            # 如果有多个PDF文件,只保留第一个
            if len(pdf_files) > 0:
                pdf_to_keep = pdf_files[0]
                
                # 删除该目录下的其他文件
                for file in filenames:
                    if file != pdf_to_keep:
                        file_path = os.path.join(dirpath, file)
                        try:
                            os.remove(file_path)
                            print(f"已删除: {file_path}")
                        except Exception as e:
                            print(f"删除文件失败 {file_path}: {str(e)}")

if __name__ == "__main__":
    legal_docs_dir = "法律条文/AH66-法律法条"
    
    # 确认目录存在
    if not os.path.exists(legal_docs_dir):
        print(f"目录不存在: {legal_docs_dir}")
        exit(1)
        
    # 执行清理
    print(f"开始清理目录: {legal_docs_dir}")
    clean_legal_documents(legal_docs_dir)
    print("清理完成")
