"""TexTools packs (.ttmp2), read as Penumbra packs."""
import struct, zlib, zipfile, json


def _block(b, pos):
    hsz, _, csz, usz = struct.unpack_from('<IIII', b, pos)
    if hsz < 16 or usz > 65536:
        raise ValueError('TTMP block')
    start = pos + hsz
    if csz == 32000:
        raw = b[start:start + usz]
    else:
        raw = zlib.decompressobj(-15).decompress(b[start:start + csz], usz + 1)
    if len(raw) != usz:
        raise ValueError('TTMP block size')
    return raw


def entry(b, off):
    hsz, typ, usz = struct.unpack_from('<III', b, off); head = b[off:off + hsz]
    if typ == 2:
        n = struct.unpack_from('<I', head, 20)[0]
        return b''.join(_block(b, off + hsz + struct.unpack_from('<IHH', head, 24 + i * 8)[0]) for i in range(n))[:usz]
    if typ == 4:
        nmip = struct.unpack_from('<I', head, 20)[0]; mips = [struct.unpack_from('<5I', head, 24 + i * 20) for i in range(nmip)]
        tbl = 24 + nmip * 20; out = b[off + hsz:off + hsz + mips[0][0]]
        for co, cs, ds, bo, bc in mips:
            pos = off + hsz + co
            for k in range(bc):
                out += _block(b, pos); pos += struct.unpack_from('<H', head, tbl + (bo + k) * 2)[0]
        return out
    if typ == 3:
        v = struct.unpack_from('<6I', head, 0); q = 24 + 88
        off11 = struct.unpack_from('<11I', head, q); q += 44
        bidx = struct.unpack_from('<11H', head, q); q += 22
        bcnt = struct.unpack_from('<11H', head, q); q += 22
        nmesh, nmat, nlod, ibs, eg, _ = struct.unpack_from('<HHBBBB', head, q); q += 8

        def sect(i):
            pos = off + hsz + off11[i]; out = b''
            for k in range(bcnt[i]):
                out += _block(b, pos); pos += struct.unpack_from('<H', head, q + (bidx[i] + k) * 2)[0]
            return out
        stack = sect(0); runtime = sect(1); vb = [sect(2 + i) for i in range(3)]; eb = [sect(5 + i) for i in range(3)]; ib = [sect(8 + i) for i in range(3)]
        voff = [0] * 3; ioff = [0] * 3; cur = 0x44 + len(stack) + len(runtime); data = b''
        for i in range(3):
            voff[i] = cur; data += vb[i] + eb[i]; cur += len(vb[i]) + len(eb[i]); ioff[i] = cur; data += ib[i]; cur += len(ib[i])
        hdr = struct.pack('<IIIHH3I3I3I3IBBBB', v[5], len(stack), len(runtime), nmesh, nmat, *voff, *ioff,
                          *[len(x) for x in vb], *[len(x) for x in ib], nlod, ibs, eg, 0)
        return hdr + stack + runtime + data
    raise ValueError(typ)


def unpack(z):
    """Map TexTools pages to in-memory Penumbra options. Never extract game paths to disk."""
    from io import BytesIO
    if z.getinfo('TTMPL.mpl').file_size > 16 * 1024**2:
        raise ValueError('TTMPL > 16 MiB')
    data = json.loads(z.read('TTMPL.mpl'))
    if z.getinfo('TTMPD.mpd').file_size > 512 * 1024**2:
        raise ValueError('TTMPD > 512 MiB')
    blob = z.read('TTMPD.mpd')
    output = BytesIO()
    seen = {}

    def option(name, mods):
        files = {}
        for mod in mods or []:
            key = mod['FullPath'].replace(chr(92), '/').lower()
            if not key.startswith('chara/') or '..' in key.split('/') or key.endswith('.meta'):
                continue
            offset = mod['ModOffset']
            if offset not in seen:
                size = mod['ModSize']
                if offset < 0 or size <= 0 or offset + size > len(blob):
                    raise ValueError('TTMP offset')
                raw = entry(memoryview(blob)[offset:offset + size].tobytes(), 0)
                if output.tell() + len(raw) > 768 * 1024**2:
                    raise ValueError('TTMP > 768 MiB')
                seen[offset] = f'textools/{offset}.' + key.split('.')[-1]
                dest.writestr(seen[offset], raw)
            files[key] = seen[offset]
        return dict(Name=name, Files=files)

    with zipfile.ZipFile(output, 'w') as dest:
        groups = []
        for page in data.get('ModPackPages') or []:
            for group in page['ModGroups']:
                options = group['OptionList']
                multi = group.get('SelectionType') == 'Multi'
                active = [i for i, o in enumerate(options) if o.get('IsChecked')]
                default = sum(1 << i for i in active) if multi else next(iter(active), 0)
                groups.append(dict(Name=group['GroupName'], Type='Multi' if multi else 'Single',
                                   DefaultSettings=default, Version=0, Priority=0,
                                   Options=[option(o['Name'], o['ModsJsons']) for o in options]))
        meta = dict(FileVersion=4, Name=data.get('Name'), Author=data.get('Author'),
                    Groups=groups, DefaultData=option('', data.get('SimpleModsList')))
        dest.writestr('meta.json', json.dumps(meta))
    return zipfile.ZipFile(output)
