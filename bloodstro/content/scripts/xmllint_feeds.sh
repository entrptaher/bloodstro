#!/bin/bash
# Generate feeds with the test suite, then validate them with xmllint (apt: libxml2-utils).
set -e
cd "$(dirname "$0")"
./standalone.sh test -k "write feeds for external xml validation" >/dev/null
xmllint --noout /tmp/bloodstro-content-feeds/rss.xml /tmp/bloodstro-content-feeds/sitemap.xml
echo "xmllint: rss.xml and sitemap.xml are well-formed"
