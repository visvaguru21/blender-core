"""Reference fixtures matching the plan's four explicit catalogue examples."""
from build123d import Axis, Box, Circle, Cylinder, Pos, RectangleRounded, extrude, fillet


def reference_fillet():
    stock=Box(60,40,20)
    return fillet(stock.edges().filter_by(Axis.Z),6)


def reference_counterbore():
    stock=Box(60,40,12)
    through=Cylinder(3.3,14)
    bore=Pos(0,0,6-6.5/2)*Cylinder(5.5,6.5)
    return stock-through-bore


def reference_bezel():
    # Housing has R3 vertical corners. The R2 opening is a one millimetre
    # display recess; the R4 outer rim maintains two millimetres of wall.
    housing=fillet(Box(80,50,16).edges().filter_by(Axis.Z),3)
    opening=RectangleRounded(60,35,2)
    recess=Pos(0,0,7)*extrude(opening,amount=1)
    rim=Pos(0,0,8)*extrude(RectangleRounded(64,39,4)-opening,amount=1.5)
    return housing-recess+rim
