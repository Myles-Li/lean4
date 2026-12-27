#!/usr/bin/env ruby
# SPDX-License-Identifier: MIT
# An independent cross-check of the separate tail-deletion family.
require_relative 'check'

class TailClient
  def edits(old, now)
    changes = [{'range'=>{'start'=>point(4,0), 'end'=>point(5,0)}, 'text'=>''}]
    check(apply_ranges(old,changes) == now, 'wrong deletion')
    changes
  end

  def run(lean, texts)
    session(lean, texts, false)
  end
end

def tail_cases
  [[1,2,1],[1,2,2],[7,19,7],[7,19,19]].to_h do |g,h,rhs|
    proof = g == 1 ? "example : f = #{rhs} := rfl" : "theorem test : f = #{rhs} := rfl\n#print axioms test"
    text = <<~LEAN
      mutual
        def f : Nat := g
        def g : Nat := #{g}
        def h : Nat := #{h}
        def k : Nat := 3
      end
      #print f
      #reduce f
      #{proof}
      #check Nat
    LEAN
    ["g#{g}-h#{h}-rhs#{rhs}", [text, text.sub("  def k : Nat := 3\n", '')]]
  end
end

def read_tail(lean, path)
  ENV['LEAN_NUM_THREADS'] = '1'
  info, status = Open3.capture2e(lean, '--version')
  check(status.success?, info)
  data = {'lean'=>info.strip, 'ruby'=>RUBY_DESCRIPTION, 'cases'=>{}}
  File.open(path, 'wx') do |f|
    begin
      tail_cases.each do |name,texts|
        row = data['cases'][name] = {'warm'=>TailClient.new.run(lean,texts)}
        row['fresh'] = texts.map { |t| session(lean,[t],false) }
        row['cli'] = texts.map do |t|
          out,err,code = Open3.capture3(lean, '-j1', '--json', '--stdin', stdin_data:t)
          {'stdin'=>t, 'stdout'=>out, 'stderr'=>err, 'exit'=>code.exitstatus}
        end
      end
    ensure
      Zlib::GzipWriter.wrap(f) { |gz| gz.write(JSON.generate(data)) }
    end
  end
end

def wanted(text, shifted)
  line = text.lines.index("#print f\n")
  ref = shifted ? 'h' : 'g'
  value = text.match(/def #{ref} : Nat := (\d+)/)[1]
  result = [diag(span(line,0,6),3,"def f : Nat :=\n#{ref}"), diag(span(line+1,0,7),3,value)]
  proof = text.lines[line+2].strip
  rhs = proof.match(/f = (\d+)/)[1]
  named = proof.start_with?('theorem')
  if value != rhs
    if named
      msg = "Not a definitional equality: the left-hand side\n  f\nis not definitionally equal to the right-hand side\n  #{rhs}"
      result << diag(span(line+2,0,proof.size),1,msg)
    end
    msg = "Type mismatch\n  rfl\nhas type\n  ?m.5 = ?m.5\nbut is expected to have type\n  f = #{rhs}"
    result << diag(span(line+2,proof.size-3,proof.size),1,msg)
  end
  if named
    msg = value == rhs ? "'test' does not depend on any axioms" : "'test' depends on axioms: [sorryAx]"
    result << diag(span(line+3,0,6),3,msg)
  end
  result << diag(span(text.lines.size-1,0,6),3,'Nat : Type')
end

def validate_tail(data, mode)
  puts "#{data['lean']} / tail / #{mode}"
  check(data.fetch('cases').keys.sort == tail_cases.keys.sort, 'case inventory')
  tail_cases.each do |name,texts|
    row = data['cases'].fetch(name)
    workers = [row['warm'],*row['fresh']].map { |x| x['workers'].first }
    check(workers.uniq.size == 3, 'shared worker')
    warm = check_frames(row['warm'],texts,false).first
    texts.each_with_index do |t,i|
      fresh = check_frames(row['fresh'][i],[t],false).first.first.first
      cold = wanted(t,false)
      check(fresh == cold, "#{name} fresh mismatch #{fresh.inspect}")
      check_cli(row['cli'][i],t,cold)
      shift = i == 1 && mode == 'affected'
      observed = warm[i].first
      check(observed == wanted(t,shift), "#{name} v#{i+1} warm mismatch #{observed.inspect}")
      puts "#{name} v#{i+1} #{shift ? 'DIFF' : 'same'} reduced=#{observed[1]['message']} " \
        "errors=#{observed.count { |d| d['severity'] == 1 }} #{observed.find { |d| d['message'].include?('axioms') }&.fetch('message')}"
    end
  end
  puts 'PASS 8 fresh + CLI, 8 warm snapshots'
end

if $PROGRAM_NAME == __FILE__
  if ARGV[0] == 'record'
    read_tail(File.absolute_path(ARGV.fetch(1)), ARGV.fetch(2))
  else
    mode, *paths = ARGV
    check(%w[affected clean].include?(mode) && paths.any?, 'usage: ruby tail.rb affected|clean FILE.json.gz ...')
    paths.each { |path| validate_tail(JSON.parse(Zlib::GzipReader.open(path, &:read)), mode) }
  end
end
