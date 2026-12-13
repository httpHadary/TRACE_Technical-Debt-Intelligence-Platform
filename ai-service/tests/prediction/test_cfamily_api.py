"""Verified read-only CFamily API surface, backed only by synthetic archives."""
import http.client
import json
from threading import Thread

from prediction.forecasting_mvp.api import create_server
from prediction.forecasting_mvp.persistence_flow import build
from test_cfamily_native import cfamily_fixture


def test_cfamily_file_risk_api_is_get_only_verified_and_separate(tmp_path):
    fixture = cfamily_fixture(tmp_path)
    from prediction.forecasting_multilanguage.native_cfamily import ingest
    source = ingest(fixture[0], fixture[1], fixture[2], 'native_sqale_index_minutes')
    registry = tmp_path/'registry'; registry.mkdir()
    manifest = build(source, registry/'cfamily')
    server = create_server(registry, port=0)
    thread = Thread(target=server.serve_forever, daemon=True); thread.start()
    root = f"/api/mvp/v1/bundles/{manifest['bundle_id']}/repositories/synthetic-cpp/file-risk"
    try:
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        conn.request('GET', root)
        response = conn.getresponse(); body = json.loads(response.read())
        assert response.status == 200
        assert body['status'] == 'AVAILABLE'
        assert body['data'][0]['semantics'] == 'PER_FILE_NATIVE_MEASURES_NOT_SUMMED_NOT_PROJECT_FORECAST'
        assert body['data'][0]['files'][0]['provenance']['analysis_id'] == 'synthetic-analysis'
        conn.close()
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        conn.request('GET', f"/api/mvp/v1/bundles/{manifest['bundle_id']}/repositories/synthetic-cpp/cfamily-analysis")
        response = conn.getresponse(); analysis = json.loads(response.read()); conn.close()
        assert response.status == 200 and analysis['status'] == 'AVAILABLE'
        evidence = analysis['data'][0]
        assert evidence['coverage']['status'] == 'COMPLETE'
        assert evidence['cache']['status'] == 'DISABLED'
        assert evidence['debt']['status'] == 'PROJECT_AGGREGATE_ONLY'
        assert evidence['forecast']['file_forecast'] == 'UNSUPPORTED'
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        conn.request('POST', root)
        assert conn.getresponse().status == 405
        conn.close()
    finally:
        server.shutdown(); server.server_close(); thread.join()


def test_file_risk_api_reverifies_artifacts_on_every_request(tmp_path):
    fixture = cfamily_fixture(tmp_path)
    from prediction.forecasting_multilanguage.native_cfamily import ingest
    source = ingest(fixture[0], fixture[1], fixture[2], 'native_sqale_index_minutes')
    registry = tmp_path/'registry'; registry.mkdir()
    manifest = build(source, registry/'cfamily')
    server = create_server(registry, port=0)
    thread = Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        path = registry/'cfamily'/'source.json'
        path.write_text(path.read_text().replace('synthetic-analysis', 'tampered-analysis'))
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        conn.request('GET', f"/api/mvp/v1/bundles/{manifest['bundle_id']}/repositories/synthetic-cpp/file-risk")
        assert conn.getresponse().status == 409
        conn.close()
    finally:
        server.shutdown(); server.server_close(); thread.join()


def test_preliminary_standalone_analysis_is_published_and_served_separately(tmp_path):
    from prediction.forecasting_multilanguage.cfamily_analysis.evidence import publish_artifact
    from prediction.forecasting_multilanguage.cfamily_analysis.syntax import standalone_analysis

    registry = tmp_path/'registry'; registry.mkdir()
    analysis = standalone_analysis({'upload/main.cpp': b'int main() { return 0; }\n'})
    published = publish_artifact(registry, 'uploaded-fixture', analysis)
    server = create_server(registry, port=0)
    thread = Thread(target=server.serve_forever, daemon=True); thread.start()
    try:
        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        conn.request('GET', '/api/mvp/v1/cfamily-analysis/uploaded-fixture')
        response = conn.getresponse(); body = json.loads(response.read()); conn.close()
        assert response.status == 200 and body['status'] == 'AVAILABLE'
        assert body['data'][0]['repository_id'] == 'uploaded-fixture'
        assert body['data'][0]['artifact_sha256'] == published['artifact_sha256']

        conn = http.client.HTTPConnection('127.0.0.1', server.server_port)
        conn.request('GET', '/api/mvp/v1/cfamily-analysis')
        response = conn.getresponse(); listing = json.loads(response.read()); conn.close()
        assert response.status == 200 and listing['status'] == 'AVAILABLE'
        assert listing['data'][0]['analysis_tier'] == analysis['analysis_tier']
    finally:
        server.shutdown(); server.server_close(); thread.join()
