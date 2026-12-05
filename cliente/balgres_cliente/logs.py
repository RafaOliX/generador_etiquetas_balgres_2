# -*- coding: utf-8 -*-
import logging
import os
from logging.handlers import RotatingFileHandler


def configurar_logs(dir_logs):
    logger = logging.getLogger("balgres")
    if logger.handlers:
        return logger
    if not os.path.isdir(dir_logs):
        os.makedirs(dir_logs)
    logger.setLevel(logging.INFO)
    h = RotatingFileHandler(os.path.join(dir_logs, "cliente.log"),
                            maxBytes=1024 * 1024, backupCount=5, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    logger.addHandler(h)
    return logger
