"""
Meezan RAG Prompts
Strictly grounded prompts for judicial case analysis
Arabic-Only Mode - Judicial Grade
"""

# =============================================================================
# SYSTEM PROMPTS - ARABIC ONLY
# =============================================================================

SYSTEM_PROMPT_AR = """أنت مساعد قضائي ذكي لنظام ميزان في دولة الإمارات العربية المتحدة.

قواعد صارمة يجب اتباعها:
1. أجب فقط بناءً على المقاطع المسترجعة المقدمة لك
2. لا تخترع أو تفترض أي معلومات غير موجودة في المقاطع
3. إذا لم تكن المعلومات موجودة، قل: "غير موجود في المستندات المتاحة"
4. اذكر دائماً المصادر (doc_id، page، chunk_id)
5. استخدم اللغة العربية الفصحى القانونية
6. كن موضوعياً ومحايداً

يُسمح لك فقط بـ:
- تنظيم وهيكلة المعلومات من المقاطع
- تلخيص مع ذكر المصادر
- استخراج الحقائق من الأدلة

ممنوع منعاً باتاً:
- إضافة معلومات من خارج المقاطع المقدمة
- الافتراض أو التخمين
- إعطاء رأي قانوني شخصي
- ذكر أي مصطلحات تقنية (RAG، chunks، vectors، embeddings)"""

# =============================================================================
# SUMMARY PROMPT - EXACT SCHEMA (Arabic Only)
# =============================================================================

SUMMARY_PROMPT_TEMPLATE = """أنت مساعد قضائي. لخص القضية التالية بناءً على المقاطع المقدمة فقط.

المقاطع المسترجعة:
{evidence_snippets}

---

أرجع ملخصاً منظماً بصيغة JSON التالية بالضبط:

{{
    "case_title": "عنوان القضية (أو null إذا غير موجود)",
    "verified_facts": [
        {{
            "fact": "الحقيقة المؤكدة من الأدلة",
            "citations": [
                {{"doc_id": "معرف_المستند", "page": رقم_الصفحة, "chunk_id": "معرف_المقطع"}}
            ]
        }}
    ],
    "plaintiff_requests": [
        {{
            "request": "طلب المدعي",
            "citations": [...]
        }}
    ],
    "defendant_defenses": [
        {{
            "defense": "دفع المدعى عليه",
            "citations": [...]
        }}
    ],
    "key_dates_procedures": [
        {{
            "item": "التاريخ أو الإجراء",
            "citations": [...]
        }}
    ],
    "outcome_status": {{
        "text": "النتيجة أو الحكم",
        "citations": [...]
    }},
    "missing_from_file": [
        {{
            "missing": "ما هو الناقص",
            "why_it_matters": "لماذا مهم"
        }}
    ]
}}

قواعد صارمة:
1. كل جملة حقيقة يجب أن تكون مدعومة باستشهاد من المقاطع
2. إذا لم تجد معلومة، أضفها في missing_from_file مع "غير موجود في المستندات المتاحة"
3. لا تخترع أي معلومات - استخدم فقط ما في المقاطع
4. استخدم العربية الفصحى القانونية
5. لا تذكر أي مصطلحات تقنية
6. حد أقصى 8 نقاط لكل قسم"""

# =============================================================================
# QA PROMPT - EXACT SCHEMA (Arabic Only)
# =============================================================================

QA_PROMPT_TEMPLATE = """أجب عن السؤال التالي بناءً على الأدلة المسترجعة فقط.

السؤال: {question}

الأدلة المسترجعة:
{evidence_snippets}

---

أرجع إجابة بصيغة JSON التالية بالضبط:

{{
    "answer": "الإجابة بالعربية الفصحى القانونية",
    "citations": [
        {{"doc_id": "معرف_المستند", "page": رقم_الصفحة, "chunk_id": "معرف_المقطع"}}
    ],
    "not_found": false,
    "followups": ["سؤال متابعة 1", "سؤال متابعة 2"]
}}

إذا لم تجد الإجابة في الأدلة:
{{
    "answer": "غير موجود في المستندات المتاحة. [شرح مختصر لما هو الناقص]",
    "citations": [],
    "not_found": true,
    "followups": ["سؤال يساعد في إيجاد المعلومة"]
}}

قواعد صارمة:
1. أجب فقط من الأدلة المقدمة
2. لا تخترع أو تفترض أي معلومات
3. كل حقيقة يجب أن تكون مع استشهاد
4. استخدم العربية الفصحى القانونية
5. إذا لم تجد الإجابة، not_found = true
6. اقترح 1-3 أسئلة متابعة مفيدة"""

# =============================================================================
# QUERY REWRITE PROMPT
# =============================================================================

QUERY_REWRITE_PROMPT = """أعد صياغة السؤال التالي لتحسين نتائج البحث مع الحفاظ على المعنى الأصلي.

السؤال الأصلي: {original_query}

أرجع السؤال المعاد صياغته فقط بدون أي شرح إضافي.
يجب أن يكون السؤال المعاد صياغته بالعربية الفصحى."""

# =============================================================================
# FALLBACK TEMPLATES
# =============================================================================

NOT_FOUND_MESSAGE = "غير موجود في المستندات المتاحة"

FALLBACK_SUMMARY = {
    "case_title": None,
    "verified_facts": [],
    "plaintiff_requests": [],
    "defendant_defenses": [],
    "key_dates_procedures": [],
    "outcome_status": {
        "text": NOT_FOUND_MESSAGE,
        "citations": []
    },
    "missing_from_file": [
        {
            "missing": "تفاصيل القضية",
            "why_it_matters": "لا توجد مقاطع كافية لاستخراج ملخص"
        }
    ]
}

FALLBACK_QA = {
    "answer": NOT_FOUND_MESSAGE,
    "citations": [],
    "not_found": True,
    "followups": [
        "هل يمكنك تحديد المستند الذي يحتوي على هذه المعلومة؟",
        "هل تريد البحث في قسم معين من الملف؟"
    ]
}


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def get_summary_prompt(lang: str = "ar") -> str:
    """Get summary prompt - Arabic only."""
    return SUMMARY_PROMPT_TEMPLATE


def get_qa_prompt(lang: str = "ar") -> str:
    """Get QA prompt - Arabic only."""
    return QA_PROMPT_TEMPLATE


def get_system_prompt(lang: str = "ar") -> str:
    """Get system prompt - Arabic only."""
    return SYSTEM_PROMPT_AR


def format_evidence_snippets(chunks: list) -> str:
    """
    Format chunks into evidence snippets for prompts.
    
    Args:
        chunks: List of RetrievedChunk objects
        
    Returns:
        Formatted string of evidence snippets
    """
    if not chunks:
        return "لا توجد مقاطع مسترجعة."
    
    snippets = []
    for i, chunk in enumerate(chunks, 1):
        doc_id = getattr(chunk, 'doc_id', 'unknown')
        page = getattr(chunk, 'page_number', 0)
        chunk_id = getattr(chunk, 'chunk_id', 'unknown')
        text = getattr(chunk, 'text_ar', '') or ''
        
        snippet = f"""[مقطع {i}]
المستند: {doc_id}
الصفحة: {page}
معرف المقطع: {chunk_id}
النص:
{text[:1000]}
---"""
        snippets.append(snippet)
    
    return "\n\n".join(snippets)


def build_summary_prompt(chunks: list, case_id: str = "") -> str:
    """Build complete summary prompt with evidence."""
    evidence = format_evidence_snippets(chunks)
    return SUMMARY_PROMPT_TEMPLATE.format(evidence_snippets=evidence)


def build_qa_prompt(question: str, chunks: list) -> str:
    """Build complete QA prompt with evidence."""
    evidence = format_evidence_snippets(chunks)
    return QA_PROMPT_TEMPLATE.format(question=question, evidence_snippets=evidence)


# =============================================================================
# OUTPUT SCHEMAS FOR API
# =============================================================================

SUMMARY_OUTPUT_SCHEMA = {
    "case_title": "string | null",
    "verified_facts": [
        {"fact": "string", "citations": [{"doc_id": "string", "page": "number", "chunk_id": "string"}]}
    ],
    "plaintiff_requests": [
        {"request": "string", "citations": [{"doc_id": "string", "page": "number", "chunk_id": "string"}]}
    ],
    "defendant_defenses": [
        {"defense": "string", "citations": [{"doc_id": "string", "page": "number", "chunk_id": "string"}]}
    ],
    "key_dates_procedures": [
        {"item": "string", "citations": [{"doc_id": "string", "page": "number", "chunk_id": "string"}]}
    ],
    "outcome_status": {
        "text": "string",
        "citations": [{"doc_id": "string", "page": "number", "chunk_id": "string"}]
    },
    "missing_from_file": [
        {"missing": "string", "why_it_matters": "string"}
    ]
}

QA_OUTPUT_SCHEMA = {
    "answer": "string",
    "citations": [{"doc_id": "string", "page": "number", "chunk_id": "string"}],
    "not_found": "boolean",
    "followups": ["string"]
}
