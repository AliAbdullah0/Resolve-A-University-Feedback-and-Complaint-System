import re
from collections import Counter
from typing import List, Tuple, Dict
from database import get_prisma

# Simple stop words list
STOP_WORDS = {
    'a', 'an', 'the', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
    'of', 'with', 'by', 'from', 'is', 'are', 'was', 'were', 'be', 'been',
    'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
    'could', 'should', 'may', 'might', 'must', 'shall', 'can', 'need',
    'this', 'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we',
    'they', 'me', 'him', 'her', 'us', 'them', 'my', 'your', 'his', 'its',
    'our', 'their', 'mine', 'yours', 'hers', 'ours', 'theirs', 'what',
    'which', 'who', 'whom', 'whose', 'where', 'when', 'why', 'how', 'as',
    'if', 'then', 'than', 'so', 'no', 'not', 'only', 'own', 'same', 'such',
    'too', 'very', 'just', 'also', 'now', 'here', 'there', 'all', 'any',
    'both', 'each', 'few', 'more', 'most', 'other', 'some', 'about', 'into',
    'through', 'during', 'before', 'after', 'above', 'below', 'up', 'down',
    'out', 'off', 'over', 'under', 'again', 'further', 'please', 'complaint',
    'feedback', 'suggestion', 'issue', 'problem', 'help', 'thank', 'thanks'
}

def clean_text(text: str) -> List[str]:
    """Clean text: lowercase, remove punctuation, remove stop words."""
    # Convert to lowercase
    text = text.lower()
    # Remove punctuation
    text = re.sub(r'[^\w\s]', ' ', text)
    # Split into words
    words = text.split()
    # Remove stop words
    words = [word for word in words if word not in STOP_WORDS and len(word) > 2]
    return words

def top_terms(complaints: List[str], n: int = 10) -> List[Tuple[str, int]]:
    """Get top n terms from a list of complaint texts."""
    all_words = []
    for complaint in complaints:
        words = clean_text(complaint)
        all_words.extend(words)
    
    counter = Counter(all_words)
    return counter.most_common(n)

async def suggest_categories(text: str) -> List[Dict]:
    """Suggest categories based on keyword matching."""
    words = set(clean_text(text))
    
    prisma = get_prisma()
    # Get all categories with their keywords
    categories = await prisma.category.find_many(include={"keywords": True})
    
    category_matches = []
    for category in categories:
        keywords = [kw.keyword.lower() for kw in category.keywords]
        matching_keywords = [kw for kw in keywords if kw in words]
        
        if matching_keywords:
            category_matches.append({
                'category_id': category.id,
                'category_name': category.name,
                'matching_keywords': matching_keywords,
                'match_count': len(matching_keywords)
            })
    
    # Sort by match count and return top 2
    category_matches.sort(key=lambda x: x['match_count'], reverse=True)
    return category_matches[:2]

async def find_similar(complaint_id: int, threshold: float = 0.3) -> List[Dict]:
    """Find similar complaints using Jaccard similarity."""
    prisma = get_prisma()
    # Get the target complaint
    target = await prisma.complaint.find_unique(where={"id": complaint_id})
    
    if not target:
        return []
    
    target_words = set(clean_text(target.description))
    
    # Get all other complaints
    complaints = await prisma.complaint.find_many(where={"id": {"not": complaint_id}})
    
    similar = []
    for comp in complaints:
        comp_words = set(clean_text(comp.description))
        
        # Jaccard similarity: intersection / union
        intersection = target_words & comp_words
        union = target_words | comp_words
        
        if len(union) > 0:
            similarity = len(intersection) / len(union)
            if similarity >= threshold:
                similar.append({
                    'complaint_id': comp.id,
                    'reference_number': comp.reference_number,
                    'subject': comp.subject,
                    'score': similarity,
                    'shared_words': list(intersection)
                })
    
    # Sort by similarity score (highest first)
    similar.sort(key=lambda x: x['score'], reverse=True)
    return similar

def get_top_phrases(complaints: List[str], n: int = 10) -> List[Tuple[str, int]]:
    """Get top repeated 2-word phrases."""
    all_phrases = []
    for complaint in complaints:
        words = clean_text(complaint)
        # Create 2-word phrases
        phrases = [f"{words[i]} {words[i+1]}" for i in range(len(words) - 1)]
        all_phrases.extend(phrases)
    
    counter = Counter(all_phrases)
    return counter.most_common(n)
