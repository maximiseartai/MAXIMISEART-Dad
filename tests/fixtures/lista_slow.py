from __future__ import annotations

from typing import Final

from rozliczenia.activity_legend_file import DEFAULT_ACTIVITY_LEGEND
from rozliczenia.allowed_words import CellVocabulary, vocabulary
from rozliczenia.quantity_rules_file import DEFAULT_QUANTITY_RULES

Z_WYDANIA: Final[CellVocabulary] = vocabulary(DEFAULT_QUANTITY_RULES, DEFAULT_ACTIVITY_LEGEND, (), None)
