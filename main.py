

import sys

from PyQt6.QtWidgets import QApplication

from app.db.engine import init_db
from gui import Window


def main():
    init_db() 

    app = QApplication(sys.argv)
    window = Window()
    window.show()
    code = app.exec()

    sys.exit(code)


if __name__ == "__main__":
    main()