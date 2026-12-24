from bookwormDB.general_API import SQLAPIcall as SQLAPIcall
import json
from urllib.parse import unquote, parse_qs
import logging
import multiprocessing
import gunicorn.app.base
from datetime import datetime

def content_type(query):
    try:
        format = query['format']
    except:
        return 'text/plain'
    
    if format == "json":
        return "application/json"
    
    if format == "feather":
        return "application/octet-stream"
    
    if format == "html":
        return "text/html"
    
    return 'text/plain'

def application(environ, start_response, logfile="bookworm_queries.log"):
    method = environ.get('REQUEST_METHOD', 'GET')

    try:
        ip = environ.get('HTTP_X_FORWARDED_FOR') or environ.get('REMOTE_ADDR')
    except:
        ip = environ.get('REMOTE_ADDR')

    if method == 'POST':
        try:
            content_length = int(environ.get('CONTENT_LENGTH', 0) or 0)
        except ValueError:
            content_length = 0
        text = environ['wsgi.input'].read(content_length).decode('utf-8') if content_length else ''
    else:
        text = environ.get('QUERY_STRING', '')

    # The JSON can be sent on its own, or as query= or queryTerms=.
    raw_query = unquote(text)
    if not raw_query.lstrip().startswith('{'):
        params = parse_qs(text)
        raw_query = (params.get('query') or params.get('queryTerms') or [None])[0]

    headers = {
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Methods': 'GET, POST, PUT, OPTIONS',
        'Access-Control-Allow-Headers':
        'Origin, Accept, Content-Type, X-Requested-With, X-CSRF-Token',
        'charset': 'utf-8'
    }

    logging.debug("Received query {}".format(raw_query))
    start = datetime.now()

    if raw_query is None:
        status = '404'
        start_response(status, list(headers.items()))
        return [b'{"status":"error", "message": "You have passed invalid JSON to the Bookworm API"}']

    try:
        query = json.loads(raw_query)
        query['ip'] = ip
    except:
        response_body = "Unable to read JSON"
        status = '404'
        start_response(status, list(headers.items()))
        return [b'{"status":"error", "message": "You have passed invalid JSON to the Bookworm API"}']

    process = SQLAPIcall(query)
    response_body = process.execute()

    headers['Content-type'] = content_type(query)

    if headers['Content-type'] != 'application/octet-stream':
        response_body = bytes(response_body, 'utf-8')

    headers['Content-Length'] = str(len(response_body))
    status = '200 OK'
    start_response(status, list(headers.items()))

    query['time'] = start.timestamp()
    query['duration'] = datetime.now().timestamp() - start.timestamp()
    with open(logfile, 'a') as fout:
        json.dump(query, fout)
        fout.write("\n")
    logging.debug("Writing to log: \n{}\n".format(json.dumps(query)))
    return [response_body]

# Copied from the gunicorn docs.


def number_of_workers():
    return (multiprocessing.cpu_count() * 2) + 1

class StandaloneApplication(gunicorn.app.base.BaseApplication):
    """
    Superclassed to allow bookworm to do the running.
    """
    def __init__(self, app, options=None):
        self.options = options or {}
        self.application = app
        super(StandaloneApplication, self).__init__()

    def load_config(self):
        config = dict([(key, value) for key, value in self.options.items()
                       if key in self.cfg.settings and value is not None])
        for key, value in config.items():
            self.cfg.set(key.lower(), value)

    def load(self):
        return self.application

def run(port = 10012, workers = number_of_workers()):
    if workers==0:
        workers = number_of_workers()
        
    options = {
        'bind': '{}:{}'.format('127.0.0.1', port),
        'workers': workers,
    }
    
    StandaloneApplication(application, options).run()
    
