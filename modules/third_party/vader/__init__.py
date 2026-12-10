"""VADER sentiment (Hutto and Gilbert, 2014), MIT licence: see LICENSE.txt in this folder.

vaderSentiment.py, vader_lexicon.txt and emoji_utf8_lexicon.txt are copied unchanged from the
vaderSentiment 3.3.2 wheel on PyPI (wheel SHA-256
3bf1d243b98b1afad575b9f22bc2cb1e212b94ff89ca74f8a23a588d024ea311), so nothing has to be downloaded
on the owner's machine. Its lexicon is about 7,500 words, slang, emoticons and emoji, each rated by
ten people; it handles negation, ALL CAPS, "!!!" and words like "very" and "kind of".
"""
from .vaderSentiment import SentimentIntensityAnalyzer

__all__ = ["SentimentIntensityAnalyzer"]
