from .config import TAPS_DIR

COMMANDS = "install uninstall search update tap bottle services completions doctor"

def generate_completion(shell: str) -> str:
    if shell == "bash":
        return f"""_coffee_completions() {{
    local cur prev
    cur="${{COMP_WORDS[COMP_CWORD]}}"
    prev="${{COMP_WORDS[COMP_CWORD-1]}}"
    if [[ $COMP_CWORD -eq 1 ]]; then
        COMPREPLY=( $(compgen -W "{COMMANDS}" -- "$cur") )
    elif [[ "$prev" == "install" || "$prev" == "uninstall" || "$prev" == "bottle" ]]; then
        local formulas=$(ls {TAPS_DIR}/coffeebrewery-core/Formula 2>/dev/null | sed 's/\\.py$//')
        COMPREPLY=( $(compgen -W "$formulas" -- "$cur") )
    fi
}}
complete -F _coffee_completions coffee"""

    if shell == "zsh":
        return f"""#compdef coffee
_coffee() {{
    local -a subcmds
    subcmds=({COMMANDS})
    if (( CURRENT == 2 )); then
        _describe 'command' subcmds
    elif (( CURRENT == 3 )); then
        local -a formulas
        formulas=(${{(@f)"$(ls {TAPS_DIR}/coffeebrewery-core/Formula 2>/dev/null | sed 's/\\.py$//')"}})
        _describe 'formula' formulas
    fi
}}
compdef _coffee coffee"""

    if shell == "fish":
        return f"""complete -c coffee -f
complete -c coffee -n "__fish_use_subcommand" -a "{COMMANDS}"
complete -c coffee -n "__fish_seen_subcommand_from install uninstall bottle" -a "(ls {TAPS_DIR}/coffeebrewery-core/Formula 2>/dev/null | sed 's/\\.py\\$//')" """

    raise ValueError(f"Unsupported shell: {shell}")
