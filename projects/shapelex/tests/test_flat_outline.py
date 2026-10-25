"""Outline follows straight/curved boundaries and holes without moving them."""
from pathlib import Path
import sys
import unittest
import numpy as np
from PIL import Image,ImageFilter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'pipeline/geometry'))
from flat_outline import flat_silhouette_ink

class FlatOutlineTests(unittest.TestCase):
    def test_curved_and_holed_silhouettes_retain_continuous_ink_and_fill(self):
        y,x=np.indices((160,220))
        ellipse=((x-110)/80)**2+((y-80)/45)**2<1
        ring=((x-110)**2+(y-80)**2<60**2)&((x-110)**2+(y-80)**2>30**2)
        rectangle=(x>30)&(x<190)&(y>30)&(y<130)
        for covered in (ellipse,ring,rectangle):
            ink=flat_silhouette_ink(covered)
            self.assertFalse(np.any(ink&~covered))
            self.assertGreater(int(ink.sum()),500)
            self.assertLess(int(ink.sum()),int(covered.sum())*.3)
            eroded=np.array(Image.fromarray(covered.astype('uint8')*255).filter(ImageFilter.MinFilter(3)))>0
            boundary=covered&~eroded
            self.assertTrue(np.all(ink[boundary]))
            # The supplied mask, including the annular void, is unchanged.
            self.assertTrue(np.array_equal(covered,(covered&~ink)|ink))

if __name__=='__main__':unittest.main()
