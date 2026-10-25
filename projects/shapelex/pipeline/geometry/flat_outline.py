"""Preserve the actual flat-view silhouette while drawing a two-pixel outline."""
import numpy as np
from PIL import Image,ImageFilter


def flat_silhouette_ink(covered):
    covered=np.asarray(covered,dtype=bool)
    interior=np.asarray(Image.fromarray(covered.astype(np.uint8)*255).filter(ImageFilter.MinFilter(5)))>0
    return covered&~interior
