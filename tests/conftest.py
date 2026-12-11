"""Defina dados isolados antes de qualquer importação de backend."""
import os
import tempfile
_test_data=tempfile.TemporaryDirectory(prefix='academic-tests-')
os.environ['ACADEMIC_DATA_DIR']=_test_data.name
