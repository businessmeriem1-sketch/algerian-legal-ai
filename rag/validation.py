"""Post-generation checks. These are lexical guards: they catch missing or invented references, altered quotations,
foreign numbers and off-evidence sentences. They do NOT prove an answer is correct (a dropped negation passes)."""
import re
import config
from rag.prompting import INSUFFICIENT, evidence_text
from retrieval.textproc import tokenize, detect_language, canon_article, norm_ar, strip_accents, ART_AR, ART_FR, _digits

NUMPAT = re.compile(r'\d{2,4}\s*[-–]\s*\d{1,4}')
BRACKET = re.compile(r'\[([^\[\]]*)\]')
REF_GROUP = re.compile(r'^\s*E\s*\d+(?:\s*(?:[,;،]|-|–)\s*E?\s*\d+)*\s*$')
QUOTE = re.compile(r'«\s*([^«»]{15,}?)\s*»|“([^“”]{15,}?)”|"([^"\n]{15,}?)"')
HEADING = re.compile(r'(?:النص القانوني|الشرح|Texte juridique|Explication)\s*:', re.I)


def cited_refs(answer):
    """Evidence numbers cited as [E1], [E1, E2] or [E1-E3]."""
    refs = []
    for group in BRACKET.findall(_digits(answer)):
        if not REF_GROUP.match(group):
            continue
        for part in re.split(r'[,;،]', group):
            nums = [int(n) for n in re.findall(r'\d+', part)]
            if len(nums) == 2 and 0 < nums[1] - nums[0] < 20:
                nums = list(range(nums[0], nums[1] + 1))
            refs += [n for n in nums if n not in refs]
    return refs


def _strip_refs(text):
    return BRACKET.sub(lambda m: ' ' if REF_GROUP.match(_digits(m.group(1))) else m.group(0), text)


def _flat(text):
    """Comparison form for quotations: ignore diacritics, punctuation and spacing."""
    text = norm_ar(strip_accents(text) if detect_language(text) == 'FR' else text).lower()
    return ' '.join(re.findall(r'\w+', text))


def _articles(text):
    found = set()
    for pattern, normal in ((ART_AR, norm_ar(text)), (ART_FR, strip_accents(_digits(text).lower()))):
        for m in pattern.finditer(normal):
            found.add(canon_article(m.group(1) + (' ' + m.group(2).strip() if m.group(2) else '')))
    return found


def check_references(answer, hits):
    """Evidence ids, document numbers and article numbers must all come from the evidence."""
    ev_text = ' '.join(evidence_text(h) + ' ' + h['citation']['formatted'] for h in hits)
    problems = [f'unknown evidence id E{n}' for n in cited_refs(answer) if not 1 <= n <= len(hits)]
    body = _digits(_strip_refs(answer))
    known = {re.sub(r'\s', '', n).replace('–', '-') for n in NUMPAT.findall(_digits(ev_text))}
    problems += [f'number {n} not in evidence' for n in NUMPAT.findall(body) if re.sub(r'\s', '', n).replace('–', '-') not in known]
    ev_arts = _articles(ev_text) | {canon_article(h['citation'].get('article_number')) for h in hits}
    problems += [f'article {a} not in evidence' for a in sorted(_articles(body) - ev_arts)]
    return problems


def validate_answer(answer, hits, lang, min_support=None):
    """Return (code, problems). code is None when the answer passes."""
    text = (answer or '').strip()
    if not text or not re.search(r'\w', _strip_refs(HEADING.sub(' ', text))):
        return 'empty_response', ['the model returned no text']
    if INSUFFICIENT in text:
        return 'model_insufficient_evidence', ['the model reported that the evidence does not answer the question']
    if not cited_refs(text):
        return 'missing_citations', ['no evidence citation [E#] in the answer']
    min_support = config.LLM_MIN_SUPPORT if min_support is None else min_support
    problems = check_references(text, hits)
    sources = [evidence_text(h) + ' ' + h['citation']['formatted'] + ' ' + h['citation'].get('document_title', '') for h in hits]
    flat_sources = [_flat(s) for s in sources]
    for groups in QUOTE.findall(text):
        quote = next(g for g in groups if g)
        for piece in re.split(r'…|\.\.\.', quote):
            if len(_flat(piece)) >= 15 and not any(_flat(piece) in s for s in flat_sources):
                problems.append(f'quotation not found in evidence: {piece.strip()[:60]}')
    body = HEADING.sub('\n', _digits(_strip_refs(text)))
    ev_digits = set(re.findall(r'\d+', _digits(' '.join(sources))))
    loose = re.sub(r'(?m)^\s*\d{1,2}[.)]\s', ' ', NUMPAT.sub(' ', body))      # ignore list markers
    problems += [f'figure {n} not in evidence' for n in dict.fromkeys(re.findall(r'\d{2,}', loose)) if n not in ev_digits]
    if detect_language(body) not in (None, lang):
        problems.append(f'answer is not in the requested language ({lang})')
    else:
        vocabulary = {t for s in sources for t in tokenize(s, lang)}
        for sentence in re.split(r'(?<=[.!?؟؛])\s+|\n+', body):
            tokens = [t for t in tokenize(sentence, lang) if not t.startswith('n:')]
            if len(tokens) >= 4 and sum(t in vocabulary for t in tokens) / len(tokens) < min_support:
                problems.append(f'statement not supported by evidence: {sentence.strip()[:60]}')
    return ('unsupported_answer', problems) if problems else (None, [])
