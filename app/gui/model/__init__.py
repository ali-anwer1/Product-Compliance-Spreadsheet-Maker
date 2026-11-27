"""What the window shows, worked out without Tkinter – so it can be tested where there is no display.

The Tk code (main.py, widgets.py, screens\\*.py) only builds widgets and calls these functions.

One module per area (refactor, 26 Nov – was one 1,335-line model.py); everything is re-exported here,
so the screens and the tests keep writing `model.X`."""
from gui.model.common import *  # noqa: F401,F403
from gui.model.projects import *  # noqa: F401,F403
from gui.model.ai import *  # noqa: F401,F403
from gui.model.products import *  # noqa: F401,F403
from gui.model.review import *  # noqa: F401,F403
from gui.model.new_project import *  # noqa: F401,F403
from gui.model.rank import *  # noqa: F401,F403
