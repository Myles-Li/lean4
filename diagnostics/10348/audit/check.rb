#!/usr/bin/env ruby
# SPDX-License-Identifier: MIT
# Validate recorded requests, responses, edits and outcomes offline.
require_relative 'probe'

def apply_ranges(text, changes)
  changes.each do |c|
    a,b = c['range'].values_at('start','end')
    i,j = [a,b].map { |p| text.lines.take(p['line']).join.size + p['character'] }
    text = text[0...i] + c['text'] + text[j..]
  end
  text
end

def check_frames(s, texts, probe_alias)
  check(s['exit'] == 0 && s['stderr'] == '', 'LSP process failure')
  check(s['workers'].size == 2*texts.size && s['workers'].uniq.size == 1, 'worker changed')
  check(s['flags'] == (probe_alias ? %w[--server -Dserver.reportDelayMs=5] : %w[--server]), 'server flags')
  uri = current = pending = ds = first = target = nil
  v = appends = 0
  results = []
  done = false
  s['messages'].each do |dir,m|
    method, p, id = m.values_at('method','params','id')
    if dir == '>' && method
      check(!pending, 'overlapping requests')
      case method
      when 'initialize'
        check(!!p.dig('capabilities','lean','incrementalDiagnosticSupport') == probe_alias, 'capability mismatch')
      when 'textDocument/didOpen', 'textDocument/didChange'
        check(!done && results.size == v, 'unfinished version')
        doc = p.fetch('textDocument')
        uri ||= doc['uri']
        v += 1
        check(doc['uri'] == uri && doc['version'] == v, 'wrong editor URI or version')
        if v == 1
          check(method == 'textDocument/didOpen', 'no opening')
          current = doc.fetch('text')
        else
          check(method == 'textDocument/didChange', 'reopened document')
          current = apply_ranges(current, p.fetch('contentChanges'))
        end
        check(current == texts.fetch(v-1), 'unexpected document content')
        ds = first = target = nil
      when 'textDocument/waitForDiagnostics'
        check(p == {'uri'=>uri, 'version'=>v} && !done && v > results.size, 'bad fence')
      when 'textDocument/definition'
        check(probe_alias && first && !target && p == {'textDocument'=>{'uri'=>uri}, 'position'=>point(3,16)},
              'bad definition request')
      when 'textDocument/didClose'
        check(results.size == texts.size && p.dig('textDocument','uri') == uri, 'early close')
        done = true
      end
      pending = [method,id] if id
    elsif dir == '<' && method == 'textDocument/publishDiagnostics' && !done
      check(v > results.size && p['uri'] == uri && p['version'] == v, 'wrong diagnostic URI or version')
      if p['isIncremental']
        check(probe_alias && ds, 'append before full replacement')
        appends += 1
      else
        ds = []
      end
      ds.concat(p.fetch('diagnostics'))
    elsif dir == '<' && id && !method
      check(pending && pending.last == id && !m.key?('error'), 'wrong or failed response')
      result = m.fetch('result')
      case pending.first
      when 'textDocument/waitForDiagnostics'
        check(result == {} && ds && !ds.empty?, 'missing diagnostics or failed fence')
        if first
          check(first == ds && (!probe_alias || target), 'unstable diagnostic set or missing definition response')
          results << [ds, target]
        else
          first = ds.dup
        end
      when 'textDocument/definition'
        result.each { |link| check(link['targetUri'] == uri, 'wrong definition URI') }
        target = result.map { |link| link.except('targetUri') }
      end
      pending = nil
    end
  end
  check(done && !pending && results.size == texts.size, 'incomplete session')
  [results, appends]
end

def span(line,a,b)
  {'start'=>point(line,a), 'end'=>point(line,b)}
end

def diag(range, severity, msg)
  d = {'range'=>range, 'fullRange'=>range, 'source'=>'Lean 4', 'severity'=>severity, 'message'=>msg}
  d['code'] = 'lean.unknownIdentifier' if msg.start_with?('Unknown identifier')
  d
end

def unknown(name, range)
  quoted = 96.chr + name + 96.chr
  diag(range, 1, "Unknown identifier #{quoted}\n\nNote: A private declaration #{quoted} " \
    "(from the current module) exists but would need to be public to access here.")
end

def expected(text, fault, actual)
  if text.end_with?("#eval 1\n")
    r = span(text.lines.size-1,0,5)
    return [[diag(r, 3, '1')],nil] unless fault
    panic_msg = actual.find { |d| d['message'].match?(/\APANIC at .*addAndCompileExprForEval .*assertion violation: .*contains declName/) }
    check(!!panic_msg, 'missing panic diagnostic')
    return [[diag(r,3,panic_msg['message']), diag(r,1,'unknown goal')], nil]
  end
  later = text.include?('public def later')
  exported = text.include?('public abbrev')
  hidden = !exported && (later || text.include?('public def middle'))
  hidden = !hidden if fault
  r = span(3,14,24)
  loc = exported ? span(1,14,24) : span(1,7,17)
  target = hidden ? [] : [{'originSelectionRange'=>r,'targetRange'=>loc,'targetSelectionRange'=>loc}]
  ds = []
  ds << unknown('PrefixType',r) if hidden
  ds << unknown('later',span(7,27,32)) unless later
  ds << diag(span(8,0,6),3,"#{text.lines.last.split.last} : Nat")
  [ds,target]
end

def check_cli(record, text, expected_ds)
  check(record['stdin'] == text && record['stderr'] == '', 'CLI input or stderr')
  check(record['exit'] == (expected_ds.any? { |d| d['severity'] == 1 } ? 1 : 0), 'CLI exit')
  actual = record['stdout'].lines.map do |line|
    m = JSON.parse(line)
    r = %w[pos endPos].map { |key| point(m[key]['line']-1, m[key]['column']) }
    [r, {'error'=>1,'information'=>3}.fetch(m['severity']), m['data']]
  end
  want = expected_ds.map { |d| [d['range'].values_at('start','end'), d['severity'], d['message']] }
  check(actual.sort_by(&:last) == want.sort_by(&:last), 'CLI diagnostics')
end

def verify(data, mode, verbose: true)
  cases = {'alias'=>CASES,'eval'=>EVAL_CASES}.fetch(data.fetch('suite'))
  probe_alias = data['suite'] == 'alias'
  check(data['script'] == Digest::SHA256.file(File.join(__dir__,'probe.rb')).hexdigest, 'probe.rb changed')
  check(data['warm'].keys.sort == cases.keys.sort, 'case inventory')
  all_texts = cases.values.flatten.uniq
  keys = all_texts.map { |text| Digest::SHA256.hexdigest(text) }.sort
  check(%w[cli fresh].all? { |name| data.fetch(name).keys.sort == keys }, 'missing cold control')
  sessions = data['warm'].values + data['fresh'].values
  check(sessions.map { |s| s['workers'].first }.uniq.size == sessions.size, 'shared worker')
  puts "#{data['lean']} / #{data['suite']} / #{mode}" if verbose
  appends = 0
  all_texts.each do |text|
    key = Digest::SHA256.hexdigest(text)
    cold = expected(text,false,nil)
    fresh, n = check_frames(data['fresh'].fetch(key), [text], probe_alias)
    appends += n
    check(fresh.first == cold, "fresh mismatch #{text}")
    check_cli(data['cli'].fetch(key), text, cold.first)
  end
  cases.each do |name, texts|
    rows, n = check_frames(data['warm'].fetch(name), texts, probe_alias)
    appends += n
    rows.each_with_index do |row,i|
      fault = mode == 'affected' && %w[add drop delete].include?(name) && i == 1
      want = expected(texts[i], fault, row.first)
      check(row == want, "warm mismatch #{name} v#{i+1} #{row.inspect[0,500]}")
      if verbose
        msgs = row.first.map { |d| d['message'].lines.first.strip[0,32] }
        puts "#{name} v#{i+1} #{fault ? 'DIFF' : 'same'} #{msgs.join(' | ')}#{probe_alias ? " links=#{row.last.size}" : ''}"
      end
    end
  end
  puts "PASS #{all_texts.size} fresh + CLI, #{cases.values.flatten.size} warm snapshots, #{appends} append frames" if verbose
end

if $PROGRAM_NAME == __FILE__
  mode, *files = ARGV
  check(%w[affected clean].include?(mode) && files.any?, 'usage: ruby check.rb affected|clean FILE.json.gz ...')
  files.each do |path|
    verify(JSON.parse(Zlib::GzipReader.open(path, &:read)), mode)
  end
end
