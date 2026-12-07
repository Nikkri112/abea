import json

# Load pass A and pass B from ru-jev train
with open('C:\\Users\\nikki\\AppData\\Local\\absea-emotion\\cache\\ru-jev-train\\pass-a.jsonl', 'r', encoding='utf-8') as f:
    pass_a = [json.loads(line) for line in f]

with open('C:\\Users\\nikki\\AppData\\Local\\absea-emotion\\cache\\ru-jev-train\\pass-b.jsonl', 'r', encoding='utf-8') as f:
    pass_b = [json.loads(line) for line in f]

# Build lookup by document_id
pa_by_doc = {}
for doc in pass_a:
    did = doc['document_id']
    if did not in pa_by_doc:
        pa_by_doc[did] = []
    pa_by_doc[did].append(doc)

pb_by_doc = {}
for doc in pass_b:
    did = doc['document_id']
    if did not in pb_by_doc:
        pb_by_doc[did] = []
    pb_by_doc[did].append(doc)

# For each document, compare aspects
total = 0
agreed = 0
conflicts = 0

for did in sorted(set(list(pa_by_doc.keys()) + list(pb_by_doc.keys()))):
    pa_docs = pa_by_doc.get(did, [])
    pb_docs = pb_by_doc.get(did, [])
    
    pa_aspects = {}
    for doc in pa_docs:
        for asp in doc['aspects']:
            pa_aspects[asp['aspect_id']] = asp
    
    pb_aspects = {}
    for doc in pb_docs:
        for asp in doc['aspects']:
            pb_aspects[asp['aspect_id']] = asp
    
    all_aspect_ids = set(pa_aspects.keys()) | set(pb_aspects.keys())
    
    for aid in all_aspect_ids:
        pa = pa_aspects.get(aid) if aid in pa_aspects else None
        pb = pb_aspects.get(aid) if aid in pb_aspects else None
        
        total = total + 1
        
        pa_status = pa['status'] if pa else None
        pb_status = pb['status'] if pb else None
        pa_emotion = pa['emotion'] if pa else None
        pb_emotion = pb['emotion'] if pb else None
        
        pa_mentions = pa['mentions'] if pa else []
        pb_mentions = pb['mentions'] if pb else []
        
        mentions_match = False
        if len(pa_mentions) == len(pb_mentions):
            pa_span_set = set((tuple(m['aspect_span']), tuple(m['opinion_span'])) for m in pa_mentions)
            pb_span_set = set((tuple(m['aspect_span']), tuple(m['opinion_span'])) for m in pb_mentions)
            mentions_match = pa_span_set == pb_span_set
        
        if pa_status is not None and pb_status is not None:
            status_match = pa_status == pb_status
        else:
            status_match = (pa_status is None and pb_status is None)
        
        if pa_emotion is not None and pb_emotion is not None:
            emotion_match = pa_emotion == pb_emotion
        else:
            emotion_match = (pa_emotion is None and pb_emotion is None)
        
        conservative_match = status_match and emotion_match and mentions_match
        
        if conservative_match:
            agreed = agreed + 1
        else:
            conflicts = conflicts + 1

print('Total: ' + str(total))
print('Agreed (conservative): ' + str(agreed))
print('Conflicts: ' + str(conflicts))
print('Agreement rate: ' + str(agreed/total if total > 0 else 0))

# Also check the numbers match task-71
if agreed == 1398 and conflicts == 21:
    print('MATCH: 1398/1419 agreement with 21 conflicts')
else:
    print('Do not match: expected 1398/1419 with 21 conflicts')