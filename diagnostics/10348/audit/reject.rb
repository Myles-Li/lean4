#!/usr/bin/env ruby
# SPDX-License-Identifier: MIT
# Make one deliberate change at a time in memory. Never edit the recorded files.
require_relative 'check'

def rejects(input, mode, title, expected)
  data = JSON.parse(input)
  s = data['warm'].fetch('drop')
  frames = s['messages'].map(&:last).select { |m| m['method'] == 'textDocument/publishDiagnostics' }
  v2 = frames.map { |m| m['params'] }.select { |p| p['version'] == 2 }
  yield s, v2
  begin
    verify(data, mode, verbose:false)
  rescue RuntimeError => error
    raise unless error.message.start_with?(expected)
    puts "REJECT #{title} (#{expected})"
    return
  end
  raise "accepted altered record: #{title}"
end

mode, path = ARGV
check(%w[affected clean].include?(mode) && path, 'usage: ruby reject.rb affected|clean FILE-alias.json.gz')
input = Zlib::GzipReader.open(path, &:read)
verify(JSON.parse(input), mode, verbose:false)
rejects(input, mode, 'missing publication', 'missing diagnostics') do |s,_|
  s['messages'].reject! { |_,m| m['method']=='textDocument/publishDiagnostics' && m.dig('params','version')==2 }
end
rejects(input, mode, 'wrong version', 'wrong diagnostic') { |_,v| v.last['version'] = 1 }
rejects(input, mode, 'wrong URI', 'wrong diagnostic') { |_,v| v.last['uri'] += '.other' }
rejects(input, mode, 'append without base', 'append before') { |_,v| v.first['isIncremental'] = true }
rejects(input, mode, 'stale marker', 'warm mismatch') do |_,v|
  v.flat_map { |p| p['diagnostics'] }.find { |d| d['message']=='202 : Nat' }['message'] = '201 : Nat'
end
rejects(input, mode, 'wrong severity', 'warm mismatch') do |_,v|
  v.flat_map { |p| p['diagnostics'] }.find { |d| d['severity']==1 }['severity'] = 2
end
rejects(input, mode, 'lost canary', 'warm mismatch') do |_,v|
  v.each { |p| p['diagnostics'].reject! { |d| d.dig('range','start','line')==7 } }
end
rejects(input, mode, 'unfinished wait', 'wrong or failed response') do |s,_|
  s['messages'].find { |d,m| d=='<' && m['id']==5 && !m['method'] }.last['error'] = {}
end
rejects(input, mode, 'different worker', 'worker changed') { |s,_| s['workers'].last[1] += 1 }
rejects(input, mode, 'incorrect edit', 'unexpected document') do |s,_|
  s['messages'].find { |_,m| m['method']=='textDocument/didChange' }.last['params']['contentChanges'][0]['text']='!'
end
