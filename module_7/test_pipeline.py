"""Exercise both entry points without credentials, network or real files."""

import json
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch

from s3_fetch import download_applicant_data


class PipelineTests(unittest.TestCase):
    @patch("s3_fetch.boto3.client")
    def test_parameters(self, client):
        download_applicant_data("sample", "data", "test.json", "us-west-2")
        client.assert_called_once_with("s3", region_name="us-west-2")
        client.return_value.download_file.assert_called_once_with("sample", "data", "test.json")

    @patch("s3_fetch.boto3.client")
    def test_notebook(self, client):
        path = Path(__file__).with_name("grad-cafe-pipeline.ipynb")
        cells = json.loads(path.read_text(encoding="utf-8"))["cells"]
        client.return_value.download_file.side_effect = (
            lambda bucket, key, target: Path(target).write_text('[{}]', encoding="utf-8")
        )
        namespace = {}
        with tempfile.TemporaryDirectory() as folder, chdir(folder):
            for cell in cells:
                if cell["cell_type"] == "code":
                    exec("".join(cell["source"]), namespace)
        client.return_value.download_file.assert_called_once_with(
            "example-coursework-bucket", "applicant_data.json", "applicant_data_SM.json"
        )
        self.assertEqual(namespace["records"], [{}])
