#!/usr/bin/env zsh
# Forget a URL that Alfred suggests, e.g. a mistyped one that ranks first.
#   forget.zsh list [query]  -> Alfred Script Filter JSON of matching URLs
#   forget.zsh delete <url>  -> remove the URL from URL history and from Alfred's learned ranking
# Uses only /usr/bin/sqlite3, so it runs under Alfred's minimal PATH.
emulate -L zsh
setopt err_return no_unset

db_dir="${ALFRED_DB_DIR:-$HOME/Library/Application Support/Alfred/Databases}"
history_db="$db_dir/urlhistory.alfdb"
knowledge_db="$db_dir/knowledge.alfdb"
prefix='features.websearch.urls.'
sqlite=/usr/bin/sqlite3

sql_quote() {
  local sq="'"
  print -r -- "$sq${1//$sq/$sq$sq}$sq"
}

list() {
  local q; q=$(sql_quote "${1:-}")
  # URL history rows first (newest first), then URLs Alfred still ranks but no longer lists in history.
  "$sqlite" -readonly -cmd '.timeout 2000' "$history_db" "
    ATTACH $(sql_quote "file:$knowledge_db?mode=ro") AS k;
    WITH urls(url, ts, src) AS (
      SELECT item, max(ts), 'history' FROM history GROUP BY item
      UNION ALL
      SELECT substr(item, length('$prefix') + 1), max(ts), 'learned' FROM k.knowledge
        WHERE item LIKE '$prefix%' AND substr(item, length('$prefix') + 1) NOT IN (SELECT item FROM history)
        GROUP BY item
    ),
    hits AS (
      SELECT * FROM urls WHERE instr(lower(url), lower($q)) > 0
      ORDER BY src = 'learned', ts DESC LIMIT 50
    )
    SELECT json_object('items', CASE WHEN count(*) = 0
      THEN json_array(json_object('title', 'No remembered URL matches', 'subtitle', 'Alfred has nothing to forget for this text', 'valid', json('false')))
      ELSE json_group_array(json_object(
        'title', url, 'arg', url, 'autocomplete', url,
        'subtitle', CASE src WHEN 'history' THEN '↵ Forget: remove from URL history and learned ranking'
                             ELSE '↵ Forget: remove learned ranking (already gone from URL history)' END,
        'quicklookurl', url,
        'text', json_object('copy', url, 'largetype', url)))
      END)
    FROM hits;" 2>/dev/null || print -r -- '{"items":[{"title":"Could not read Alfred databases","subtitle":"'"$db_dir"'","valid":false}]}'
}

delete() {
  local url=${1:?url required}; local u; u=$(sql_quote "$url")
  local k; k=$(sql_quote "$prefix$url")
  local n1 n2
  n1=$("$sqlite" -cmd '.timeout 5000' "$history_db" "DELETE FROM history WHERE item = $u; SELECT changes();")
  n2=$("$sqlite" -cmd '.timeout 5000' "$knowledge_db" "
    DELETE FROM knowledge WHERE item = $k; SELECT changes();
    DELETE FROM latching WHERE item = $k;")
  print -r -- "Forgot $url (history: $n1, learned: ${n2%%$'\n'*})"
}

case ${1:-} in
  list) shift; list "${1:-}" ;;
  delete) shift; delete "${1:-}" ;;
  *) print -u2 "usage: forget.zsh list [query] | delete <url>"; exit 2 ;;
esac
