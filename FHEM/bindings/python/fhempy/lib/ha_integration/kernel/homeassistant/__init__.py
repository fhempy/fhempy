"""fhempy's slim core for Home Assistant integrations.

The integrations and the files which only define the interface (entities,
registries, config flows, ...) are the unchanged ones of Home Assistant,
downloaded by installer.py. Files in this directory win over them: they replace
the parts which would pull in the big rest of Home Assistant (web server,
recorder, users, cloud, templates, automations). An integration which needs one
of the missing parts fails with a ModuleNotFoundError naming it.
"""

from pkgutil import extend_path

import httpx2
import lazy_ssl
import probatio
from probatio import BuildPolicy, set_build_policy
from probatio.compat import install_as_voluptuous

__path__ = extend_path(__path__, __name__)

# like Home Assistant: libraries importing httpx or voluptuous share the
# replacements
httpx2.alias_httpx()
install_as_voluptuous()
set_build_policy(BuildPolicy.LAZY)
# resolved here, not in the event loop
_ = probatio.to_field_list

lazy_ssl.install()

from .util.httpx2_ssl import setup_certifi_ssl_context  # noqa: E402

setup_certifi_ssl_context()
