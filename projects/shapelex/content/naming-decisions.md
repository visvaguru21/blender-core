# Naming decisions

- **Bevel / Chamfer:** both remain canonical entries for familiar engineering
  vocabulary. Their exact usage can overlap; the plate variants distinguish an
  angled edge face from the operation name. Search aliases do not make one a
  synonym of the other.
- **Face offset:** tool-specific “Press Pull” and “Push Pull” are hidden search
  aliases; the displayed name stays tool-neutral.
- **Thicken:** “Solidify” is a hidden software command alias.
- **Stadium:** selected as the canonical mathematical name for the 2D shape;
  “obround”, “pill shape” and “racetrack” are searchable aliases.
- **Trapezoid:** the common US term is canonical; “trapezium” is an alias. The
  full catalogue should document the regional meaning difference before scale.
- **Bezel:** “basil” intentionally appears as a common mishearing for both
  Bevel and Bezel so search presents the likely confusion pair.

These are editorial MVP choices, not a claim that every term has been checked
against a complete ISO/ASME source bibliography.

## Polyhedron examples and edge interpretation

- Archimedean entries use uniform solids with equal edges and regular faces.
  The snub cube uses one handedness of the 24 proper signed permutations of
  `(1, 1/t, t)`, with `t` the positive tribonacci root. Topology and regularity
  are checked independently of the vertex generator. See the
  [SageMath polytope reference](https://doc.sagemath.org/html/en/reference/discrete_geometry/sage/geometry/polyhedron/library.html).
- The trapezohedron example is the polar dual of a regular pentagonal
  antiprism, with ten congruent kite faces. Edge denotes its shorter edge;
  the longer edge is also measured. See
  [Wolfram MathWorld: Trapezohedron](https://mathworld.wolfram.com/Trapezohedron.html).
- The geodesic sphere example is a frequency-two subdivided icosahedron.
  Edge denotes the shorter of its two strut lengths. Its dome is an equatorial
  half, preserving the sphere's scale; newly split rim edges are shorter.
- Generic bipyramid and low-poly examples are illustrative variants; their
  minimum edge is the sample Edge. Stellated octahedron instead reports the
  edge of each constituent tetrahedron, before their intersection splits edges.
