
import re

from functools import lru_cache


# Ngu canh xac dinh ten chu nha
OWNER_CONTEXT = re.compile(
    r"\b(?:chủ nhà|chủ trọ|chính chủ)"
    r"\s*[:=]?\s*"
    r"(?:(?:anh|chị|cô|chú|bác|ông|bà)\s+)?$",
    re.IGNORECASE
)


# Nhan dien vi tri khai bao dia chi
ADDRESS_MARKER = re.compile(
    r"(?:\bđịa chỉ|\bđịa điểm|đ/c)"
    r"\s*[:=]\s*",
    re.IGNORECASE
)


# Nhan dien diem ket thuc dia chi
ADDRESS_STOP = re.compile(
    r"[;\n!?]|,\s*(?=giá|diện tích|"
    r"liên hệ|sđt|chủ nhà|tiền cọc)",
    re.IGNORECASE
)


# 1. Nap Underthesea khi can su dung
@lru_cache(maxsize=1)
def get_backend():

    import underthesea

    return underthesea


# 2. Loai bo gia tri trung lap
def unique_values(values):

    result = []
    seen = set()

    for value in values:

        key = " ".join(
            value.casefold().split()
        )

        if key not in seen:

            seen.add(key)
            result.append(value)

    return result


# 3. Gom cac nhan BIO thanh thuc the
def collect_entities(sentence, tagged_words):

    entities = []

    current_type = None
    current_start = None
    current_end = None

    cursor = 0

    def flush():

        nonlocal current_type
        nonlocal current_start
        nonlocal current_end

        if current_type is not None:

            entities.append({
                "type": current_type,

                "text": sentence[
                    current_start:current_end
                ],

                "start": current_start,

                "end": current_end
            })

        current_type = None
        current_start = None
        current_end = None

    for row in tagged_words:

        if len(row) < 4:

            flush()
            continue

        word = str(row[0]).strip()

        tag = str(row[-1])

        if not word:

            flush()
            continue

        # Doi chieu token voi van ban goc
        parts = word.split()

        pattern = r"\s+".join(
            re.escape(part)
            for part in parts
        )

        match = re.search(
            pattern,
            sentence[cursor:],
            re.IGNORECASE
        )

        if not match:

            flush()
            continue

        start = cursor + match.start()

        end = cursor + match.end()

        cursor = end

        prefix, _, entity_type = tag.partition("-")

        if entity_type not in ("PER", "LOC"):

            flush()
            continue

        if prefix == "B":

            flush()

            current_type = entity_type
            current_start = start
            current_end = end

        elif (
            prefix == "I"
            and current_type == entity_type
            and not sentence[
                current_end:start
            ].strip()
        ):

            current_end = end

        else:

            flush()

    flush()

    return entities


# 4. Nhan dien ten chu nha theo ngu canh
def find_owner_names(sentence, entities):

    names = []

    for entity in entities:

        if entity["type"] != "PER":
            continue

        left_context = sentence[
            :entity["start"]
        ]

        if OWNER_CONTEXT.search(left_context):

            names.append(entity["text"])

    return names


# 5. Nhan dien dia chi co can cu
def find_addresses(sentence, entities):

    addresses = []

    for marker in ADDRESS_MARKER.finditer(
        sentence
    ):

        start = marker.end()

        remaining = sentence[start:]

        stop = ADDRESS_STOP.search(
            remaining
        )

        end = (
            start + stop.start()
            if stop
            else len(sentence)
        )

        # Yeu cau co thuc the dia danh
        # nam trong phan dia chi
        has_location = any(

            entity["type"] == "LOC"

            and entity["start"] >= start

            and entity["end"] <= end

            for entity in entities
        )

        if not has_location:
            continue

        candidate = sentence[
            start:end
        ].strip(" ,.;:")

        if candidate and len(candidate) <= 200:

            addresses.append(candidate)

    return addresses


# 6. Phan tich NLP
def analyze_text(text, backend=None):

    result = {
        "owner_name": None,
        "address": None,
        "person_candidates": [],
        "location_candidates": [],
        "token_count": 0
    }

    if not text or not text.strip():

        return result

    if backend is None:

        backend = get_backend()

    owner_names = []
    addresses = []
    persons = []
    locations = []

    # Xu ly theo tung dong va tung cau
    for line in text.splitlines():

        if not line.strip():
            continue

        sentences = backend.sent_tokenize(
            line
        )

        cursor = 0

        for sentence in sentences:

            # Chi xu ly cau co trong van ban goc
            position = line.find(
                sentence,
                cursor
            )

            if position < 0:
                continue

            cursor = position + len(sentence)

            tokens = backend.word_tokenize(
                sentence
            )

            result["token_count"] += len(
                tokens
            )

            tagged_words = backend.ner(
                sentence
            )

            entities = collect_entities(
                sentence,
                tagged_words
            )

            for entity in entities:

                if entity["type"] == "PER":

                    persons.append(
                        entity["text"]
                    )

                elif entity["type"] == "LOC":

                    locations.append(
                        entity["text"]
                    )

            owner_names.extend(
                find_owner_names(
                    sentence,
                    entities
                )
            )

            addresses.extend(
                find_addresses(
                    sentence,
                    entities
                )
            )

    owner_names = unique_values(
        owner_names
    )

    addresses = unique_values(
        addresses
    )

    result["person_candidates"] = (
        unique_values(persons)
    )

    result["location_candidates"] = (
        unique_values(locations)
    )

    # Khong tu y chon khi co nhieu gia tri
    if len(owner_names) == 1:

        result["owner_name"] = owner_names[0]

    if len(addresses) == 1:

        result["address"] = addresses[0]

    return result
