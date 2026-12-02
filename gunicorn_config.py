# gunicorn_config.py

bind = "0.0.0.0:5000"
workers = 4 # Ajuste este número conforme a sua CPU (ex: `nproc`)
accesslog = "-"
errorlog = "-"
loglevel = "info"
