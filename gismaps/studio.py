"""gismaps.studio: the Map Studio (see ``gismaps.look.studio``).

    from gismaps import studio
    made = studio.studio(explorer="cyclones", area="bay_of_bengal", theme="paper_atlas", chart="ridgeline")

    python -m gismaps.studio options
    python -m gismaps.studio make --explorer cyclones --area bay_of_bengal --theme paper_atlas --outputs poster,gif,video
"""
import sys

from .look.studio import ALIAS, AUTHOR, NATIVE, ORIENTATIONS, OUTPUTS, code, explorers, main, options, scene, studio, validate  # noqa: F401

if __name__ == "__main__":
    sys.exit(main())
