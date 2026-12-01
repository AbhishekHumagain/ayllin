"""Explainable vacancy-email relevance; no AI calls, submissions, or mailbox changes."""
import json
import re
from datetime import datetime, timezone
from .config import data_dir
from .store import connect


def contains(text, phrase):
    return re.search(r'(?<![a-z0-9])' + re.escape(phrase) + r'(?![a-z0-9])', text, re.I) is not None


def vacancy_email(subject, sender='', snippet=''):
    text = (subject + ' ' + snippet).lower()
    if re.search(r'thanks for applying|thank you for (your )?application|application (received|status|update)|verification code|security alert|reacted to|popular in your network|create account', subject, re.I):
        return False
    if re.search(r'friday flyday|flight|travel deals|cash back|gift card|credit card', text):
        return False
    if re.search(r'\b(jobs?|vacanc(?:y|ies)|hiring|recruiting|career opportunities)\b', subject, re.I):
        return True
    # "Opportunity" alone is insufficient: require a role or explicit recruiting context.
    return bool(re.search(r'opportunit|role', subject, re.I) and re.search(r'engineer|developer|scientist|analyst|remote|hiring|recruit', text))


def primary_text(email):
    if email.get('primary_excerpt'):
        return (email.get('role_title','') + ' ' + email['primary_excerpt']).lower()
    detail = email.get('detail') or email.get('snippet') or ''
    # Do not boost the primary role using a secondary job in a combined promotion.
    detail = re.split(r'Similar Opportunities:|Explore 100\+|Regards,|Unsubscribe', detail, flags=re.I)[0]
    if 'Role Overview' not in detail:
        detail = detail[:1800]
    return (email['subject'] + ' ' + detail).lower()


def evaluate(email, profile):
    text = primary_text(email)
    subject = email['subject'].lower()
    score, reasons, gaps = 0, [], list(email.get('review_gaps', []))
    skills = [skill for skill in profile.get('skills',[]) if contains(text,skill)]
    # A role family is one piece of evidence, not multiple overlapping keyword bonuses.
    families = [
        (r'data (analytics|analyst|engineer)|analytics engineer|business intelligence|power bi', 30, 'Data/analytics role aligns with your latest resume'),
        (r'\.net|c#|asp\.net', 28, '.NET/C# aligns with your enterprise backend experience'),
        (r'back.?end|full.?stack', 24, 'Backend/full-stack work aligns with your software projects'),
        (r'software engineer|software developer|\bswe\b', 18, 'Software engineering aligns with your documented experience'),
        (r'technical lead|solution architect|integration architect', 16, 'Technical leadership relates to your team-lead background'),
        (r'business analyst', 12, 'Some overlap with analytics and stakeholder reporting')]
    for pattern, points, reason in families:
        if re.search(pattern, text):
            score += points
            reasons.append(reason)
            break
    if skills:
        score += min(24, len(skills)*4)
        reasons.append('Documented skill overlap: ' + ', '.join(skills[:8]))
    if re.search(r'performance optim|debug|data model|databases|apis|pipelines|infrastructure', text) and score:
        score += 8
        reasons.append('Overlap with API, data, debugging, or performance work in your resumes')
    if re.search(r'senior|\bsr\.|technical lead', text) and score:
        score += 5
        reasons.append('Senior/lead scope is consistent with your software experience')
    if 'intern' in subject or re.search(r'\bjunior\b', subject):
        score -= 8
        gaps.append('Intern/junior targeting may underuse your experience; desired level is unconfirmed')
    digest = bool(re.search(r'jobs (in|posted)|latest .*jobs|new jobs|career opportunities', subject))
    if digest:
        score = min(score, 28)
        gaps.append('Mixed digest: matching a subject or one listed role does not match every vacancy')
    for keyword, label in [('cuda','CUDA'),('webgpu','WebGPU'),('glsl','GLSL'),('c++','C++'),('natural sweetener','natural-product science'),('preference data','preference-data/rubric specialization')]:
        if contains(text,keyword) and not any(contains(skill,keyword) for skill in profile.get('skills',[])):
            score -= 8
            gaps.append(label + ' is requested but not documented in the supplied resumes')
    if re.search(r'principal|director|professor|mechanical design', text):
        score -= 5
        gaps.append('Specialized or higher-level requirements need individual review')
    if score <= 0:
        reasons.append('Little direct role or skill evidence in the available email text')
    score = max(0, min(80, score))
    evidence = 'selected email body reviewed' if email.get('detail') else 'subject/snippet only'
    return dict(email, relevance_score=score, match_band='Higher overlap' if score>=40 else ('Some overlap' if score>=18 else 'Low/unclear overlap'),
                reasons=reasons, gaps=gaps, evidence=evidence,
                caution='Relevance heuristic, not a qualification probability. Opening status, employer legitimacy, availability, and eligibility are unverified.')


def list_jobs():
    snapshot_path = data_dir() / 'job-mail-snapshot.json'
    snapshot = json.loads(snapshot_path.read_text()) if snapshot_path.exists() else {'emails':[], 'fetched_at':None, 'window':'latest 50 local inbox headers'}
    profile_path = data_dir() / 'job-profile.json'
    profile = json.loads(profile_path.read_text()) if profile_path.exists() else {'skills':[], 'sources':[], 'summary':'Resume profile not configured'}
    review_path = data_dir() / 'job-email-review.json'
    reviews = json.loads(review_path.read_text()) if review_path.exists() else {}
    emails = {e['id']: dict(e, **reviews.get(e['id'], {})) for e in snapshot['emails']}
    # Local metadata-only worker continues adding recent vacancy headers without scope expansion.
    with connect() as db:
        for row in db.execute("SELECT external_id,title,sender AS context,received_at AS starts_at,source_url FROM vacancy_email_history UNION ALL SELECT external_id,title,context,starts_at,source_url FROM imported_items WHERE provider='gmail' AND kind='email'"):
            if row['external_id'] in emails:
                continue
            if vacancy_email(row['title'],row['context']):
                emails[row['external_id']] = {'id':row['external_id'],'subject':row['title'],'sender':row['context'],'snippet':'',
                    'detail':'','received_at':datetime.fromtimestamp(row['starts_at'],timezone.utc).isoformat() if row['starts_at'] else '',
                    'url':row['source_url'],'detail_source':'Local worker metadata only'}
    results = [evaluate(e, profile) for e in emails.values() if vacancy_email(e['subject'],e.get('sender',''),e.get('snippet',''))]
    results.sort(key=lambda e:(-e['relevance_score'], -(datetime.fromisoformat(e['received_at'].replace('Z','+00:00')).timestamp() if e.get('received_at') else 0),e['id']))
    # Deduplicate exact repeated subject/sender alerts, retaining all original message links.
    grouped = {}
    for result in results:
        key = (result.get('sender','').lower(), result['subject'].lower())
        link = {'url':result['url'], 'received_at':result.get('received_at')}
        if key not in grouped:
            grouped[key] = dict(result, repeats=1, related_messages=[link])
        else:
            previous = grouped[key]
            related = previous['related_messages'] + [link]
            # Prefer the newest email, not the highest keyword score of an older digest.
            if result.get('received_at','') > previous.get('received_at',''):
                grouped[key] = dict(result, repeats=previous['repeats']+1, related_messages=related)
            else:
                previous['repeats'] += 1
                previous['related_messages'] = related
    entries = sorted(grouped.values(), key=lambda e:(-e['relevance_score'], -(datetime.fromisoformat(e['received_at'].replace('Z','+00:00')).timestamp() if e.get('received_at') else 0), e['id']))
    from .integrations.sync import overview
    from .notifications import status as notification_status
    gmail_sync = next(s for s in overview()['sources'] if s['provider']=='gmail')
    return {'sync':gmail_sync,'notifications':notification_status(),'profile':profile,'emails':entries,'email_count':len(results),'group_count':len(grouped),
            'fetched_at':snapshot.get('fetched_at'),'window':snapshot.get('window'),'search_complete':snapshot.get('search_complete',False),
            'note':'Email-level ranking, not a complete individual-vacancy extraction. Selected bodies were read through the connected Gmail tool; standalone worker remains metadata-only. No Gmail labels or messages were changed.'}
