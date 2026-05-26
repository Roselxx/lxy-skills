"""知识库检索模块 - 关键词搜索 Markdown 文档"""
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class KnowledgeBaseError(Exception):
    """知识库操作异常"""


class DocumentChunk:
    """文档片段"""

    def __init__(self, file_path: str, file_name: str, section: str, content: str):
        self.file_path = file_path
        self.file_name = file_name
        self.section = section
        self.content = content

    @property
    def source_label(self) -> str:
        """来源标注"""
        section_info = f" §{self.section}" if self.section else ""
        return f"{self.file_name}{section_info}"


class KnowledgeBase:
    """知识库检索 - 扫描 knowledge/ 目录下的 Markdown 文档，支持关键词搜索"""

    def __init__(self, root_path: str):
        self.root_path = root_path
        self._chunks: List[DocumentChunk] = []
        self._file_names: Dict[str, str] = {}  # 文件名 -> 文件路径

    def load(self) -> None:
        """扫描并加载所有 Markdown 文档"""
        root = Path(self.root_path)
        if not root.exists():
            raise KnowledgeBaseError(
                f"知识库路径不存在: {self.root_path}。请检查配置中的 knowledge_base.root_path。"
            )

        md_files = list(root.rglob("*.md"))
        if not md_files:
            logger.warning("知识库路径中未找到 .md 文件: %s", self.root_path)
            return

        self._chunks = []
        for md_file in sorted(md_files):
            try:
                content = md_file.read_text(encoding="utf-8")
                file_name = md_file.relative_to(root).as_posix()

                # 按标题切分段落
                file_chunks = self._split_by_headings(content, str(md_file), file_name)
                self._chunks.extend(file_chunks)
                self._file_names[file_name] = str(md_file)

                logger.info("已加载文档: %s (%d 个片段)", file_name, len(file_chunks))
            except Exception as e:
                logger.warning("加载文档失败 %s: %s", md_file, e)

        logger.info("知识库加载完成，共 %d 个文档，%d 个片段", len(md_files), len(self._chunks))

    def _split_by_headings(
        self, content: str, file_path: str, file_name: str
    ) -> List[DocumentChunk]:
        """按 Markdown 标题将文档切分为段落"""
        chunks = []
        # 匹配 Markdown 标题 (## 开头)
        heading_pattern = re.compile(r"^(#{1,4})\s+(.+)$", re.MULTILINE)

        # 找到所有标题位置
        headings = list(heading_pattern.finditer(content))

        if not headings:
            # 没有标题，整个文档作为一个段落
            chunks.append(
                DocumentChunk(
                    file_path=file_path,
                    file_name=file_name,
                    section="",
                    content=content.strip(),
                )
            )
            return chunks

        for i, match in enumerate(headings):
            level = len(match.group(1))
            title = match.group(2).strip()
            start = match.end()
            # 内容到下一个标题开始或文档结束
            end = headings[i + 1].start() if i + 1 < len(headings) else len(content)
            chunk_content = content[start:end].strip()

            if chunk_content:
                chunks.append(
                    DocumentChunk(
                        file_path=file_path,
                        file_name=file_name,
                        section=title,
                        content=chunk_content,
                    )
                )

        return chunks

    def search(self, query: str, top_k: int = 5) -> List[DocumentChunk]:
        """关键词搜索

        Args:
            query: 搜索查询
            top_k: 返回的最大结果数

        Returns:
            匹配的文档片段列表，按相关性排序
        """
        if not self._chunks:
            return []

        # 中文分词：按词组拆分查询
        keywords = self._extract_keywords(query)
        if not keywords:
            return []

        scored = []
        for chunk in self._chunks:
            combined = chunk.section + " " + chunk.content
            score = 0
            for kw in keywords:
                # 计算关键词出现次数
                count = combined.lower().count(kw.lower())
                score += count
                # 标题匹配加权
                if kw.lower() in chunk.section.lower():
                    score += 3

            if score > 0:
                scored.append((score, chunk))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [chunk for _, chunk in scored[:top_k]]

    def search_by_file(self, query: str, file_name: str) -> List[DocumentChunk]:
        """在指定文件中搜索

        Args:
            query: 搜索查询
            file_name: 文件名（如 "hr_policies.md"）

        Returns:
            该文件中匹配的段落列表
        """
        results = self.search(query, top_k=100)
        return [c for c in results if c.file_name == file_name]

    @staticmethod
    def _extract_keywords(text: str) -> List[str]:
        """从文本中提取关键词（中文+英文/数字实体词）"""
        # 移除常见疑问词和语气词
        stop_words = {
            "的", "了", "是", "在", "我", "有", "和", "就", "不", "人", "都", "一",
            "一个", "上", "也", "很", "到", "说", "要", "去", "你", "会", "着",
            "没有", "看", "好", "自己", "这", "吗", "？", "什么", "怎么", "多少",
            "哪", "啊", "呢", "吧", "可以", "如何", "怎么样",
            "怎么算", "算什么", "算作", "算是",
            "怎么规定", "如何规定", "什么规定",
            "怎么办", "如何做", "怎么做",
        }
        # 提取所有连续中文字符
        chinese_text = "".join(re.findall(r"[\u4e00-\u9fff]+", text))

        # 对停用词进行降序排序，优先匹配长停用词
        sorted_stop_words = sorted(stop_words, key=len, reverse=True)
        # 将停用词从文本中移除
        cleaned = chinese_text
        for sw in sorted_stop_words:
            cleaned = cleaned.replace(sw, "")

        # 提取非中文的实体词（字母数字混合，长度 >= 2）
        non_chinese_tokens = re.findall(r"[a-zA-Z0-9]{2,}", text)

        # 从清理后的中文文本中提取词组
        words = set()
        if cleaned:
            segments = re.findall(r"[\u4e00-\u9fff]{2,}", cleaned)
            for seg in segments:
                words.add(seg)
                # 对长度 > 2 的词段，同时提取所有 2-gram 子串
                for i in range(len(seg) - 1):
                    words.add(seg[i : i + 2])

            # 如果清理后没有匹配到 2+ 连续字符但有内容，按双字词拆分
            if not words and len(cleaned) >= 2:
                for i in range(len(cleaned) - 1):
                    words.add(cleaned[i : i + 2])

        # 添加非中文实体词
        for token in non_chinese_tokens:
            words.add(token.lower())

        return sorted(words, key=len, reverse=True)

    def get_file_path(self, file_name: str) -> Optional[str]:
        """获取文件名对应的完整路径"""
        return self._file_names.get(file_name)