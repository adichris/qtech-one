"""Constrained JSON-LD price ingestion for explicitly approved public sites.

No browser execution, redirects, authentication, cookies, or arbitrary URL proxying.
DNS is resolved and the connection is pinned to a validated public address.
"""
import http.client
import ipaddress
import json
import re
import socket
import ssl
from decimal import Decimal
from decimal import InvalidOperation
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser
from django.conf import settings

MAX_BYTES=2*1024*1024
AGENT='DQTECHPriceBot/1.0'


def validated_destination(url, resolve=True, organisation=None):
    parsed=urlsplit(url)
    try:
        port=parsed.port
        host=(parsed.hostname or '').encode('idna').decode('ascii').lower()
    except (ValueError,UnicodeError):
        raise ValueError('Invalid source address.')
    if parsed.scheme!='https' or not host or parsed.username or parsed.password or port not in (None,443) or parsed.fragment:
        raise ValueError('Sources must use HTTPS on port 443 without credentials or fragments.')
    allowed={h.strip().lower() for h in settings.PRICE_SOURCE_HOSTS}
    if organisation is not None:
        from workspace.models import IntegrationSettings
        config=IntegrationSettings.objects.for_org(organisation).first()
        if config:
            allowed.update(config.price_source_hosts.splitlines())
    if host not in allowed:
        raise ValueError('This hostname has not been approved under Settings & connections.')
    addresses=[]
    if resolve:
        addresses=list(dict.fromkeys(info[4][0] for info in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)))
        if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
            raise ValueError('Only public internet destinations are permitted.')
    return parsed,host,addresses


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host, address):
        super().__init__(host,timeout=15,context=ssl.create_default_context())
        self.address=address

    def connect(self):
        sock=socket.create_connection((self.address,443),self.timeout)
        try:
            self.sock=self._context.wrap_socket(sock,server_hostname=self.host)
        except Exception:
            sock.close()
            raise


def fetch_public(url, allow_not_found=False, organisation=None):
    parsed,host,addresses=validated_destination(url,organisation=organisation)
    connection=PinnedHTTPSConnection(host,addresses[0])
    try:
        path=parsed.path or '/'
        if parsed.query:
            path+='?'+parsed.query
        connection.request('GET',path,headers={'User-Agent':AGENT,'Accept':'text/html,application/ld+json,application/json,text/plain','Accept-Encoding':'identity'})
        response=connection.getresponse()
        if response.status==404 and allow_not_found:
            return ''
        if response.status!=200:
            raise ValueError(f'Source returned HTTP {response.status}; redirects are not followed.')
        if response.getheader('Content-Encoding','identity')!='identity':
            raise ValueError('Compressed responses are not supported.')
        body=response.read(MAX_BYTES+1)
        if len(body)>MAX_BYTES:
            raise ValueError('Source exceeds the 2 MB response limit.')
        return body.decode('utf-8',errors='replace')
    finally:
        connection.close()


class JSONLDParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active=False
        self.buffer=[]
        self.documents=[]

    def handle_starttag(self,tag,attrs):
        if tag=='script' and dict(attrs).get('type','').lower()=='application/ld+json':
            self.active=True
            self.buffer=[]

    def handle_data(self,data):
        if self.active:
            self.buffer.append(data)

    def handle_endtag(self,tag):
        if tag=='script' and self.active:
            self.active=False
            try:
                self.documents.append(json.loads(''.join(self.buffer)))
            except (ValueError,RecursionError):
                pass


def products_from_html(text, vendor):
    parser=JSONLDParser()
    parser.feed(text)
    if text.lstrip().startswith(('{','[')):
        try:
            parser.documents.append(json.loads(text))
        except (ValueError,RecursionError):
            pass
    result=[]
    def walk(node,depth=0):
        if depth>20 or len(result)>=200:
            return
        if isinstance(node,list):
            for item in node[:500]:
                walk(item,depth+1)
        elif isinstance(node,dict):
            types=node.get('@type',[])
            types=[types] if isinstance(types,str) else types
            if 'Product' in types and isinstance(node.get('name'),str):
                offers=node.get('offers',[])
                offers=[offers] if isinstance(offers,dict) else offers
                if isinstance(offers,list):
                    for offer in offers[:50]:
                        if not isinstance(offer,dict):
                            continue
                        try:
                            price=Decimal(str(offer.get('price',offer.get('lowPrice',''))))
                        except InvalidOperation:
                            continue
                        currency=str(offer.get('priceCurrency','')).upper()
                        if not price.is_finite() or price<0 or price>=Decimal('10000000000') or not re.fullmatch('[A-Z]{3}',currency):
                            continue
                        seller=offer.get('seller',{})
                        seller=seller.get('name',vendor) if isinstance(seller,dict) else vendor
                        result.append({'product':node['name'][:180], 'vendor':str(seller)[:120],
                            'category':str(node.get('category','Electronics'))[:80], 'price':price.quantize(Decimal('.01')),'currency':currency})
            for key in ('@graph','itemListElement','item','mainEntity'):
                if key in node:
                    walk(node[key],depth+1)
    for document in parser.documents:
        walk(document)
    return result[:200]


def read_source(source):
    parsed,host,_=validated_destination(source.url,resolve=False,organisation=source.organisation)
    robots=fetch_public(f'https://{host}/robots.txt',allow_not_found=True,organisation=source.organisation)
    policy=RobotFileParser()
    policy.parse(robots.splitlines())
    if not policy.can_fetch(AGENT,source.url):
        raise ValueError('The source robots policy disallows this path.')
    rows=products_from_html(fetch_public(source.url,organisation=source.organisation),source.name)
    if not rows:
        raise ValueError('No supported JSON-LD Product offers were found. A source-specific adapter may be needed.')
    return rows
