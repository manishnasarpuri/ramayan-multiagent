"""The page for the internet: the same page as always, behind the shield. Started by the page command when RAG_HOSTED is 1."""
from pathlib import Path  # location of the page

from starlette.middleware import Middleware  # a layer around the server
from streamlit.starlette import App  # the page as an application

from ramayana_rag.access.journal import open_journal  # security events
from ramayana_rag.config.settings import get_settings  # limits and files
from ramayana_rag.streamlit_app.shield import Shield  # the layer

open_journal(get_settings().journal_file)  # from the first request on
app = App(Path(__file__).with_name("page.py"), middleware=[Middleware(Shield, proxies=get_settings().proxies)])  # found by Streamlit under this name
