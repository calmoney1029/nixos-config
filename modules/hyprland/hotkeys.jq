def identity: [(.modmask | tostring), .key, (.dispatcher | sub("^HL\\.Dispatcher\\("; "") | sub("\\)$"; "") | sub("^function: .*"; "callback"))] | join("\t");
INDEX($guide | split("\n")[] | select(length > 0) | split("\t"); .[:3] | join("\t")) as $labels
| map(. as $binding | ($labels[$binding | identity]) as $label
    | if $label then
        {key: $label[3], action: $label[4], known: true}
      else
        {key: ([if (.modmask % 2) == 1 then "Shift" else empty end,
                 if ((.modmask / 4 | floor) % 2) == 1 then "Ctrl" else empty end,
                 if ((.modmask / 8 | floor) % 2) == 1 then "Alt" else empty end,
                 if ((.modmask / 64 | floor) % 2) == 1 then "Super" else empty end,
                 .key] | join(" + ")),
         action: (if .description != "" then .description else .dispatcher end), known: false}
      end)
