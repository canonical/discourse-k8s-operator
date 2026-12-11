#!/usr/bin/env python3
# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.
"""Discourse integration tests."""

import logging
import re
import time
from typing import Dict

import jubilant
import pytest
import requests
from boto3 import client
from botocore.config import Config

from charm import PROMETHEUS_PORT

from . import types
from .conftest import JUJU_WAIT_TIMEOUT

logger = logging.getLogger(__name__)


@pytest.mark.abort_on_fail
def test_active(app: types.App, juju: jubilant.Juju):
    """Check that the charm is active.
    Assume that the charm has already been built and is running.
    """
    status = juju.status()
    assert status.apps[app.name].units[app.name + "/0"].is_active


@pytest.mark.abort_on_fail
def test_prom_exporter_is_up(app: types.App, juju: jubilant.Juju):
    """
    arrange: given charm in its initial state
    act: when the metrics endpoint is scraped
    assert: the response is 200 (HTTP OK)
    """
    status = juju.status()
    assert app.name + "/0" in status.apps[app.name].units
    cmd = f"/usr/bin/curl -m 30 http://localhost:{PROMETHEUS_PORT}/metrics"
    juju.exec(cmd, unit=app.name + "/0", wait=60)


@pytest.mark.abort_on_fail
@pytest.mark.usefixtures("app")
def test_setup_discourse(
    app_config: Dict[str, str],
    requests_timeout: float,
    discourse_address: str,
):
    """Check discourse servers the registration page."""
    session = requests.session()
    logger.info("Getting registration page")
    # Send request to bootstrap page and set Host header to app name (which the application
    # expects)
    response = session.get(
        f"{discourse_address}/finish-installation/register",
        headers={"Host": f"{app_config['external_hostname']}"},
        timeout=requests_timeout,
        allow_redirects=True,
    )

    if response.status_code == 403:
        # Discourse may return 403 during SAML initialization. If health check
        # (srv/status) returns 200, the service is functioning correctly and ready.
        health_response = session.get(
            f"{discourse_address}/srv/status",
            timeout=requests_timeout,
        )
        assert health_response.status_code == 200
        return

    assert response.status_code == 200


@pytest.mark.abort_on_fail
def test_s3_conf(app: types.App, juju: jubilant.Juju, s3_address: str | None):
    """Check that the bootstrap page is reachable
    with the charm configured with an S3 target.
    Assume that the charm has already been built and is running.
    This test requires an S3-compatible service (MicroCeph radosgw) deployed
    on the runner host, started by the pre-run script s3-installation.sh.
    """
    if not s3_address:
        pytest.skip("requires --s3-address argument")
        return

    s3_conf: Dict = generate_s3_config(s3_address)

    logger.info("Updating discourse hosts")

    # Discourse S3 client uses subdomain bucket routing,
    # I need to inject subdomain in the DNS (not needed if everything runs localhost)
    s3_domain = f"{s3_conf['bucket']}.s3.{s3_conf['domain']}"
    juju.exec(
        f'echo "{s3_conf["ip_address"]}  {s3_domain}" >> /etc/hosts',
        unit=app.name + "/0",
    )

    logger.info("Injected bucket subdomain in hosts, configuring settings for discourse")
    juju.config(
        app.name,
        {
            "s3_enabled": True,
            # The final URL is computed by discourse, we need to pass the main URL
            "s3_endpoint": s3_conf["endpoint"],
            "s3_bucket": s3_conf["bucket"],
            "s3_secret_access_key": s3_conf["credentials"]["secret-key"],
            "s3_access_key_id": s3_conf["credentials"]["access-key"],
            # Default localstack region
            "s3_region": s3_conf["region"],
        },
    )
    juju.wait(jubilant.all_active)

    logger.info("Discourse config updated, checking bucket content")

    # Configuration for boto client
    s3_client_config = Config(
        region_name=s3_conf["region"],
        s3={
            "addressing_style": "virtual",
        },
    )

    # Configure the boto client
    s3_client = client(
        "s3",
        s3_conf["region"],
        aws_access_key_id=s3_conf["credentials"]["access-key"],
        aws_secret_access_key=s3_conf["credentials"]["secret-key"],
        endpoint_url=f"http://{s3_address}:7480",
        use_ssl=False,
        config=s3_client_config,
    )

    # Check the bucket has been created
    response = s3_client.list_buckets()
    bucket_list = [bucket["Name"] for bucket in response["Buckets"]]

    assert s3_conf["bucket"] in bucket_list

    # Check content has been uploaded in the bucket
    response = s3_client.list_objects(Bucket=s3_conf["bucket"])
    object_count = sum(1 for _ in response["Contents"])

    assert object_count > 0

    # Cleanup
    juju.config(
        app.name,
        {
            "s3_enabled": False,
            # The final URL is computed by discourse, we need to pass the main URL
            "s3_endpoint": "",
            "s3_bucket": "",
            "s3_secret_access_key": "",  # nosec B105
            "s3_access_key_id": "",
            # Default localstack region
            "s3_region": "",
        },
    )
    juju.wait(jubilant.all_active)


def generate_s3_config(s3_address: str) -> Dict:
    """Generate an S3 config for MicroCeph radosgw based tests."""
    return {
        "credentials": {"access-key": "my-lovely-key", "secret-key": "this-is-very-secret"},
        # radosgw is configured with rgw_dns_name = s3.localhost.localstack.cloud so that
        # virtual-hosted requests to {bucket}.s3.localhost.localstack.cloud are routed correctly.
        "domain": "localhost.localstack.cloud",
        "bucket": "tests",
        "region": "us-east-1",
        "ip_address": s3_address,
        # radosgw runs on port 7480 to avoid conflicting with an ingress controller on port 80.
        "endpoint": "http://s3.localhost.localstack.cloud:7480",
    }


@pytest.mark.usefixtures("app")
def test_create_category(
    app_config: Dict[str, str],
    discourse_address: str,
    admin_credentials: types.Credentials,
    admin_api_key: str,
):
    """
    arrange: A discourse application and an admin user
    act: If an admin user creates a category
    assert: A category should be created normally.
    """
    category_info = {"name": f"test-{int(time.time())}", "color": "FFFFFF"}
    response = requests.post(
        f"{discourse_address}/categories.json",
        headers={
            "Content-Type": "application/json",
            "Api-Key": admin_api_key,
            "Api-Username": "system",
            "Host": app_config["external_hostname"],
        },
        json=category_info,
        timeout=60,
    )
    assert response.ok, response.text
    category_id = response.json()["category"]["id"]
    category = requests.get(
        f"{discourse_address}/c/{category_id}/show.json",
        headers={"Host": app_config["external_hostname"]},
        timeout=60,
    ).json()["category"]

    assert category["name"] == category_info["name"]
    assert category["color"] == category_info["color"]


@pytest.mark.usefixtures("app")
def test_serve_compiled_assets(discourse_address: str):
    """
    arrange: A discourse application
    act: Access a page that does not exist
    assert: A compiled asset should be served.
    """
    response = requests.get(f"{discourse_address}/404", timeout=60)
    not_found_page = str(response.content)

    asset_matches = re.search(
        r"(onpopstate-handler).+.js", not_found_page
    )  # a non-compiled asset will be named onpopstate-handler.js
    assert asset_matches, "Compiled asset not found."


def test_relations(
    app: types.App,
    juju: jubilant.Juju,
    discourse_address: str,
    requests_timeout: int,
):
    """
    arrange: A discourse application
    act: Remove some of its relations
    assert: It should have the correct status
    """

    def srv_status():
        return requests.get(f"{discourse_address}/srv/status", timeout=requests_timeout)

    def srv_status_ok():
        """Return True when Discourse HTTP responds 200, False on connection errors."""
        try:
            return srv_status().status_code == 200
        except requests.RequestException:
            return False

    def srv_status_raises_connection_error():
        try:
            srv_status()
            return False
        except requests.RequestException:
            return True

    def all_active_and_serving(status):
        """All apps active and Discourse is serving HTTP responses."""
        return jubilant.all_active(status) and srv_status_ok()

    def relation_removed(status, endpoint):
        """Whether the relation is gone, so it can be integrated again.

        Juju 4 may still list a relation (and reject a new one) after the charm
        has already reacted to its removal.
        """
        return not status.apps[app.name].relations.get(endpoint)

    # The charm should be active when starting this test
    juju.wait(all_active_and_serving, timeout=JUJU_WAIT_TIMEOUT)
    assert srv_status().status_code == 200

    status = juju.status()
    # Detect the deployed PostgreSQL app name dynamically because integration
    # jobs can reuse models where app names are not always exactly "postgresql-k8s".
    database_app = next(
        (
            app_name
            for app_name in status.apps
            if app_name.startswith("postgresql") and app_name != app.name
        ),
        None,
    )
    assert database_app is not None
    database_endpoint = f"{database_app}:database"

    # Removing the relation to postgresql should disable the charm
    juju.remove_relation(app.name, database_endpoint)
    juju.wait(
        lambda status: relation_removed(status, "database")
        and status.apps[app.name].is_waiting
        and srv_status_raises_connection_error(),
        timeout=JUJU_WAIT_TIMEOUT,
    )

    juju.integrate(app.name, database_endpoint)
    juju.wait(all_active_and_serving, timeout=JUJU_WAIT_TIMEOUT)
    assert srv_status().status_code == 200

    # Removing the relation to redis should disable the charm
    juju.remove_relation(app.name, "redis-k8s")
    juju.wait(
        lambda status: relation_removed(status, "redis")
        and status.apps[app.name].is_waiting
        and srv_status_raises_connection_error(),
        timeout=JUJU_WAIT_TIMEOUT,
    )

    juju.integrate(app.name, "redis-k8s")
    juju.wait(all_active_and_serving, timeout=JUJU_WAIT_TIMEOUT)
    assert srv_status().status_code == 200

    # Removing the relation to ingress should keep the charm active
    juju.remove_relation(app.name, "nginx-ingress-integrator")
    juju.wait(
        lambda status: relation_removed(status, "nginx-route")
        and status.apps[app.name].is_active
        and srv_status_ok(),
        timeout=JUJU_WAIT_TIMEOUT,
    )
    assert srv_status().status_code == 200

    juju.integrate(app.name, "nginx-ingress-integrator")
    juju.wait(all_active_and_serving, timeout=JUJU_WAIT_TIMEOUT)
    assert srv_status().status_code == 200
