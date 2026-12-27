"""Reading the change log. Adding to it is in utils/change_log.py."""
from ..database import FetchMode, execute_query

LOG_PAGE = 50


def get_log(before: int | None) -> dict:
    """The newest entries first. `before` is the last entry that is already shown."""
    entries = execute_query(
        "SELECT id, changed_at, changed_by, computer_user, action, target, changes FROM change_log "
        "WHERE id < COALESCE(%s, id + 1) ORDER BY id DESC LIMIT %s",
        params=(before, LOG_PAGE + 1),
        fetch=FetchMode.ALL,
        as_dict=True
    )
    return {"entries": entries[:LOG_PAGE], "has_more": len(entries) > LOG_PAGE}
