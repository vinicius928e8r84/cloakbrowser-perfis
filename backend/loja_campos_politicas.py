import re


_AUSENTE = re.compile(r'ZZSEM[A-Z]+ZZ|\{\{[^{}]*\}\}|\$\{[^{}]*\}|\bnomedamarca\b', re.I)


def para_modelo(dados):
    valores = dict(dados)
    for campo, nome in [('legal_name', 'EMPRESA'), ('business_type', 'FORMA'), ('contact_email', 'EMAIL'),
                        ('contact_phone', 'FONE'), ('domain', 'SITE')]:
        if not valores.get(campo, '').strip():
            valores[campo] = f'ZZSEM{nome}ZZ'
    if not dados.get('business', {}).get('address', '').strip():
        valores['business'] = {'address': 'ZZSEMENDERECOZZ'}
    if not dados.get('entrega_digital', {}).get('prazo', '').strip():
        valores['entrega_digital'] = {'prazo': 'ZZSEMPRAZOZZ'}
    return valores


def limpar(texto, dados):
    linhas = []
    sem_email = not dados.get('contact_email')
    sem_endereco = not dados.get('business', {}).get('address')
    for linha in texto.splitlines():
        if ('We aim to reply within business days.' in linha or linha.strip() in ('---', '<p>---</p>')
                or re.match(r'(?:<p>)?\*(?:Aviso: modelo informativo|Disclaimer \(for the store owner\))', linha)):
            continue
        linha = re.sub(r'\s*\(Monday\s*[–-]\s*\w+: [^()]+? [AP]M\)', '', linha)
        linha = re.sub(r'\(or call ([^,()]+), Monday [^()]+\)', r'(or call \1)', linha)
        linha = linha.replace(' (ZZSEMFORMAZZ)', '').replace(' (operated by ZZSEMEMPRESAZZ)', '')
        linha = linha.replace('ZZSEMEMAILZZ | ZZSEMFONEZZ', '').replace('ZZSEMEMAILZZ | ', '').replace(' | ZZSEMFONEZZ', '')
        if linha.strip() == '<p></p>':
            continue
        linha = linha.replace(' ZZSEMPRAZOZZ after', ' after')
        linha = linha.replace('contact us at ZZSEMEMAILZZ', 'contact us')
        linha = linha.replace(' (or call ZZSEMFONEZZ)', '').replace(' or call ZZSEMFONEZZ', '')
        linha = linha.replace('email ZZSEMEMAILZZ or call ', 'call ')
        if sem_email and ('with "Privacy Request"' in linha or re.fullmatch(r'(?:<p>)?Email ZZSEMEMAILZZ\.(?:</p>)?', linha)):
            continue
        if sem_endereco and 'jurisdiction of our business address' in linha:
            linha = re.sub(r'These Terms are governed by the laws of the jurisdiction of our business address[^.]*\. ?', '', linha)
        if sem_email:
            linha = linha.replace('by emailing us', 'by contacting us')
        linha = linha.replace('when you visit ZZSEMSITEZZ,', 'when you visit our store,')
        linha = linha.replace('your use of ZZSEMSITEZZ', 'your use of this store')
        linha = linha.replace(' from ZZSEMEMPRESAZZ ("we", "us")', '')
        linha = linha.replace('by contacting ZZSEMEMAILZZ', 'by contacting us')
        linha = linha.replace('Email ZZSEMEMAILZZ', 'Contact us').replace('email ZZSEMEMAILZZ', 'contact us')
        linha = linha.replace('contact ZZSEMEMAILZZ', 'contact us')
        if _AUSENTE.search(linha):
            continue
        linhas.append(linha)
    texto = '\n'.join(linhas)
    texto = re.sub(r'<ul>\s*</ul>', '', texto)
    texto = re.sub(r'<h[23]>[^<]+</h[23]>\s*(?=<h[23]>|\Z)', '', texto)
    return re.sub(r'^#{2,3} [^\n]+\s*(?=^#|\Z)', '', texto, flags=re.M)
