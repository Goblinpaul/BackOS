"""Positive control for nativo_align_measure: plants the old (pre 05:05) numbers and checks the
measurer flags them. Usage: python tools/nativo_align_control.py <tmp_out_dir>"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from nativo import tokens  # noqa: E402

tokens.CONTENT_PAD_H = 22
tokens.ITEM_PAD = 6
tokens.TOOLBAR_PAD = 12
tokens.GROUP_GAP = 10
tokens.ROW_SUB_H = 45

import nativo_align_measure  # noqa: E402

nativo_align_measure.main(sys.argv[1])
