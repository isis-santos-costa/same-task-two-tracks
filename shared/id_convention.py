# id_convention.py ---------------------------------------------------------------------------------------------

def make_task_id(track, program, kind, module, task):
    return f'{track}_{PROGRAMS[program].code}_{kind[0]}_{module}_{task}'.lower()   # a_cr_t_1_1 · b_dk_j_1_1


def make_snippet_id(task_id, action):
    return f'{task_id}_{slugify(action)}'          # a_task_1_1_data_test


def slugify(s):
    s = re.sub(r'\s*\(.*?\)', '', s)
    return re.sub(r'\W+', '_', s.lower()).strip('_')


def parse_action(action: str) -> tuple[str, str]:
    """Split 'Action Name (optional note)' into (name, note)."""
    if action is None:
        return '', ''
    name, _, note = action.partition(' (')
    return name.strip(), note.rstrip(')').strip()


def get_prog_acr(program: str) -> str:
    assert program in PROGRAMS, f'Not in the PROGRAMS registry: {program!r}. Expected: {list(PROGRAMS)}'
    return PROGRAMS[program].code
