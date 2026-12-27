#!/usr/bin/env ruby
# SPDX-License-Identifier: MIT
# Independent probe for leanprover/lean4#10348. Linux, Ruby 3 and the standard library.
require 'digest'
require 'json'
require 'open3'
require 'timeout'
require 'tmpdir'
require 'zlib'

def check(ok, why)
  raise why unless ok
end

def source(later, number, middle: false, exported: false, rename: false)
  <<~LEAN
    module
    #{'public ' if exported}abbrev PrefixType := Nat
    mutual
      def #{rename ? 'other' : 'first'} : PrefixType := 0
      #{'public ' if middle}def middle : Nat := 1
      #{'public ' if later}def later : Nat := 2
    end
    public def canary (_ : Fin later) : Nat := 0
    #check #{number}
  LEAN
end

# The first two paths revisit the opening state. Rename the first declaration
# on the final toggle. The last two paths keep the whole group public or the
# alias exported, respectively.
CASES = {
  'add' => [source(false, 101), source(true, 102), source(false, 103), source(true, 104, rename: true)],
  'drop' => [source(true, 201), source(false, 202), source(true, 203), source(false, 204, rename: true)],
  'held' => [false, true, false].each_with_index.map { |p, i| source(p, 301+i, middle: true) },
  'exported' => [false, true, false].each_with_index.map { |p, i| source(p, 401+i, exported: true) }
}.freeze

# No alias, marker, error in a fresh file, or special LSP capability.
def eval_source(first, public_g)
  (["module", "mutual", first, "  #{'public ' if public_g}def g := 1", "end", "#eval 1"].compact.join("\n") + "\n")
end
EVAL_CASES = {
  'delete' => [true, false, true].map { |p| eval_source('  def f := 0', p) },
  'insert' => [false, true, false].map { |p| eval_source('  def f := 0', p) },
  'single' => [true, false, true].map { |p| eval_source(nil, p) },
  'retained' => [true, false, true].map { |p| eval_source('  public def f := 0', p) }
}.freeze

def point(line, column)
  {'line' => line, 'character' => column}
end

# All source text here is ASCII. Apply a single exact edit per changed line.
def edits(old, now)
  old.lines.zip(now.lines).each_with_index.filter_map do |(a, b), i|
    next if a == b
    left = 0
    left += 1 while a[left] == b[left]
    tail = 0
    tail += 1 while tail < [a.size,b.size].min - left && a[-tail-1] == b[-tail-1]
    {'range' => {'start' => point(i,left), 'end' => point(i,a.size-tail)},
     'text' => b[left...(b.size-tail)]}
  end
end

class Server
  def initialize(to, from, pid)
    @to, @from, @pid = to, from, pid
    @messages = []
    @seq = 0
  end
  attr_reader :messages

  def send_message(object)
    payload = {'jsonrpc' => '2.0'}.merge(object)
    @messages << ['>', payload]
    json = JSON.generate(payload)
    @to.write("Content-Length: #{json.bytesize}\r\n\r\n#{json}")
    @to.flush
  end

  def notify(method, params)
    send_message('method' => method, 'params' => params)
  end

  def request(method, params)
    @seq += 1
    send_message('id' => @seq, 'method' => method, 'params' => params)
    Timeout.timeout(90) do
      loop do
        header = @from.gets("\r\n\r\n") or raise 'early EOF'
        bytes = Integer(header.match(/Content-Length:\s*(\d+)/i)[1])
        body = JSON.parse(@from.read(bytes))
        @messages << ['<', body]
        next unless body.key?('id')
        if %w[client/registerCapability workspace/inlayHint/refresh workspace/semanticTokens/refresh].include?(body['method'])
          send_message('id' => body['id'], 'result' => nil)
          next
        end
        check(body['id'] == @seq && !body.key?('method') && !body.key?('error') && body.key?('result'),
              "unexpected response #{body.inspect}")
        return body['result']
      end
    end
  end

  def worker(uri)
    # Linux. Verify the same --worker PID and process start tick at each fence.
    ids = Dir["/proc/#{@pid}/task/*/children"].flat_map { |f| File.read(f).split rescue [] }
    matches = ids.uniq.filter_map do |id|
      args = File.binread("/proc/#{id}/cmdline").split("\0")
      next unless args.include?('--worker') && args.include?(uri)
      [Integer(id), Integer(File.read("/proc/#{id}/stat").split(') ').last.split[19])]
    rescue Errno::ENOENT
      nil
    end
    check(matches.size == 1, "expected one live worker per URI, got #{matches.inspect}")
    matches.first
  end
end

def session(lean, texts, probe_alias)
  Dir.mktmpdir('mutual-audit-') do |dir|
    uri = "file://#{dir}/Audit.lean"
    flags = ['--server']
    caps = {}
    if probe_alias
      flags << '-Dserver.reportDelayMs=5'
      caps['lean'] = {'incrementalDiagnosticSupport'=>true}
    end
    Open3.popen3(lean, *flags, chdir: dir) do |input, output, error, wait|
      stderr = Thread.new { error.read }
      server = Server.new(input.binmode, output.binmode, wait.pid)
      server.request('initialize', {'processId'=>nil, 'rootUri'=>"file://#{dir}",
        'capabilities'=>caps})
      server.notify('initialized', {})
      workers = []
      texts.each_with_index do |text, i|
        doc = {'uri'=>uri, 'version'=>i+1}
        if i.zero?
          server.notify('textDocument/didOpen', {'textDocument'=>doc.merge('languageId'=>'lean4','text'=>text)})
        else
          server.notify('textDocument/didChange', {'textDocument'=>doc,'contentChanges'=>edits(texts[i-1],text)})
        end
        server.request('textDocument/waitForDiagnostics', doc)
        workers << server.worker(uri)
        if probe_alias
          server.request('textDocument/definition', {'textDocument'=>{'uri'=>uri}, 'position'=>point(3,16)})
        end
        server.request('textDocument/waitForDiagnostics', doc)
        workers << server.worker(uri)
      end
      server.notify('textDocument/didClose', {'textDocument'=>{'uri'=>uri}})
      server.request('shutdown', nil)
      server.notify('exit', nil)
      input.close
      code = Timeout.timeout(20) { wait.value.exitstatus }
      {'flags'=>flags, 'messages'=>server.messages, 'workers'=>workers, 'exit'=>code, 'stderr'=>stderr.value}
    ensure
      if wait.alive?
        input.close unless input.closed?
        Process.kill('TERM', wait.pid) unless wait.join(4)
      end
    end
  end
end

def capture(lean, path, suite)
  cases = {'alias'=>CASES, 'eval'=>EVAL_CASES}.fetch(suite)
  ENV['LEAN_NUM_THREADS'] = '1'
  info, status = Open3.capture2e(lean, '--version')
  check(status.success?, info)
  data = {'lean'=>info.strip, 'ruby'=>RUBY_DESCRIPTION, 'script'=>Digest::SHA256.file(__FILE__).hexdigest,
          'suite'=>suite, 'warm'=>{}, 'fresh'=>{}, 'cli'=>{}}
  File.open(path, 'wx') do |f|
    begin
      cases.each do |name, texts|
        data['warm'][name] = session(lean, texts, suite == 'alias')
        texts.each do |text|
          key = Digest::SHA256.hexdigest(text)
          next if data['fresh'].key?(key)
          data['fresh'][key] = session(lean, [text], suite == 'alias')
          out, err, code = Open3.capture3(lean, '-j1', '--json', '--stdin', stdin_data: text)
          data['cli'][key] = {'stdin'=>text, 'stdout'=>out, 'stderr'=>err, 'exit'=>code.exitstatus}
        end
      end
    ensure
      Zlib::GzipWriter.wrap(f) { |gz| gz.write(JSON.generate(data)) }
    end
  end
end

capture(File.absolute_path(ARGV[0]), ARGV[1], ARGV[2]) if $PROGRAM_NAME == __FILE__
