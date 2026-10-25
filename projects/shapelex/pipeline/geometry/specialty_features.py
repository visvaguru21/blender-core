"""Illustrative freeform, jewelry and surface texture sample geometry."""

FREEFORM_NAMES = {
    'pebble-form','blob-form','teardrop-solid','wave-form','twisted-prism','ribbon-form','mobius-strip',
    'trefoil-knot','voronoi-shell','strut-lattice','gyroid-lattice','honeycomb-lattice',
    'topology-optimized-form','parametric-fin-wall','faceted-gem-form','swoosh-form','shell-organic',
    'leaf-form','melted-form','inflated-form','bulb-form','splined-contour-solid','terrain-form','kinetic-panel'}
JEWELRY_NAMES = {
    'prong-setting','channel-setting','pave-setting','flush-setting','tension-setting','shank','gallery',
    'head-setting','bail','jump-ring','lobster-clasp','toggle-clasp','signet-face','comfort-fit-band',
    'cabochon','brilliant-cut','filigree','milgrain','knife-edge-band'}
TEXTURE_NAMES = {
    'emboss','deboss','engrave','straight-knurl','diamond-knurl','diagonal-knurl','fluting','reeding',
    'ribbed-texture','corrugation','line-texture','stippling','dimpled-texture','hammered-texture',
    'leather-grain','wood-grain-texture','edm-texture','bead-blast-texture','brushed-texture','perforation',
    'honeycomb-texture','checker-plate','anti-slip-ribs','guilloche','basket-weave','waffle-texture',
    'hobnail-texture','voronoi-texture','ripple-texture','faceted-texture','pyramid-texture','scale-texture',
    'sunburst','concentric-rings'}
FREEFORM_VARIANTS={'draft-'+n for n in FREEFORM_NAMES}
JEWELRY_VARIANTS={'draft-'+n for n in JEWELRY_NAMES}
TEXTURE_VARIANTS={'draft-'+n for n in TEXTURE_NAMES}

from specialty_freeform import build_freeform
from specialty_jewelry import build_jewelry
from specialty_textures import build_texture
