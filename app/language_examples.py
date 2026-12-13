"""Runnable demonstrations and exercise starters for the language catalog."""
import re
from textwrap import dedent, indent

from .languages import LANGUAGES, NATIVE_DIAGNOSTIC_LANGUAGES

BASICS = ("maximum", "passing", "summation")
EXTENDED_COURSE_LANGUAGES = tuple(
    key for key, item in LANGUAGES.items()
    if key not in NATIVE_DIAGNOSTIC_LANGUAGES and item["capabilities"]["courses"]
)
CHANGE = re.compile(r"@@([^\n]+?)\|\|([^\n]+?)@@")

# The marker in each program pairs the beginner mistake with the local edit.
PROGRAMS = {
    "typescript": (r"""
        import { readFileSync } from "node:fs";
        const values = readFileSync(0, "utf8").trim().split(/\s+/).map(Number);
    """, "", 0, (
        """
        let best = @@0||values[0]@@;
        for (const value of values) {
            if (value > best) best = value;
        }
        console.log(best);
        """,
        """
        const count = values.filter(score => score @@>||>=@@ 60).length;
        console.log(count);
        """,
        """
        const n = values[0];
        let total = 0;
        for (let i = 1; i @@<||<=@@ n; i++) {
            total += i;
        }
        console.log(total);
        """,
    )),
    "go": ("""
        package main

        import "fmt"

        func main() {
    """, "}", 4, (
        """
        values := make([]int, 3)
        for i := range values {
            fmt.Scan(&values[i])
        }
        best := @@0||values[0]@@
        for _, value := range values {
            if value > best {
                best = value
            }
        }
        fmt.Println(best)
        """,
        """
        count := 0
        for i := 0; i < 3; i++ {
            var score int
            fmt.Scan(&score)
            if score @@>||>=@@ 60 {
                count++
            }
        }
        fmt.Println(count)
        """,
        """
        var n int
        fmt.Scan(&n)
        total := 0
        for i := 1; i @@<||<=@@ n; i++ {
            total += i
        }
        fmt.Println(total)
        """,
    )),
    "rust": ("""
        use std::io::{self, Read};

        fn main() {
            let mut input = String::new();
            io::stdin().read_to_string(&mut input).unwrap();
            let values: Vec<i64> = input.split_whitespace()
                .map(|word| word.parse().unwrap())
                .collect();
    """, "}", 4, (
        """
        let mut best = @@0||values[0]@@;
        for value in values {
            if value > best {
                best = value;
            }
        }
        println!("{}", best);
        """,
        """
        let count = values.iter().filter(|&&score| score @@>||>=@@ 60).count();
        println!("{}", count);
        """,
        """
        let n = values[0];
        let total: i64 = (@@1..n||1..=n@@).sum();
        println!("{}", total);
        """,
    )),
    "csharp": ("""
        using System;
        using System.Linq;

        public class MainClass {
            public static void Main() {
                long[] values = Console.In.ReadToEnd()
                    .Split((char[])null, StringSplitOptions.RemoveEmptyEntries)
                    .Select(long.Parse).ToArray();
    """, "    }\n}", 8, (
        """
        long best = @@0||values[0]@@;
        foreach (long value in values) {
            if (value > best) best = value;
        }
        Console.WriteLine(best);
        """,
        """
        int count = values.Count(score => score @@>||>=@@ 60);
        Console.WriteLine(count);
        """,
        """
        long n = values[0], total = 0;
        for (long i = 1; i @@<||<=@@ n; i++) {
            total += i;
        }
        Console.WriteLine(total);
        """,
    )),
    "php": (r"""
        <?php
        $values = array_map('intval', preg_split('/\s+/', trim(stream_get_contents(STDIN))));
    """, "", 0, (
        r"""
        $best = @@0||$values[0]@@;
        foreach ($values as $value) {
            if ($value > $best) $best = $value;
        }
        echo $best, "\n";
        """,
        r"""
        $count = 0;
        foreach ($values as $score) {
            if ($score @@>||>=@@ 60) $count++;
        }
        echo $count, "\n";
        """,
        r"""
        $n = $values[0];
        $total = 0;
        for ($i = 1; $i @@<||<=@@ $n; $i++) $total += $i;
        echo $total, "\n";
        """,
    )),
    "ruby": ("values = STDIN.read.split.map(&:to_i)", "", 0, (
        """
        best = @@0||values.first@@
        values.each { |value| best = value if value > best }
        puts best
        """,
        """
        count = values.count { |score| score @@>||>=@@ 60 }
        puts count
        """,
        """
        n = values.first
        total = (@@1...n||1..n@@).sum
        puts total
        """,
    )),
    "lua": ("", "", 0, (
        """
        local values = {io.read("*n"), io.read("*n"), io.read("*n")}
        local best = @@0||values[1]@@
        for _, value in ipairs(values) do
            if value > best then best = value end
        end
        print(best)
        """,
        """
        local count = 0
        for _ = 1, 3 do
            local score = io.read("*n")
            if score @@>||>=@@ 60 then count = count + 1 end
        end
        print(count)
        """,
        """
        local n = io.read("*n")
        local total = 0
        for i = 1, @@n - 1||n@@ do
            total = total + i
        end
        print(total)
        """,
    )),
    "bash": (r"""
        #!/usr/bin/env bash
        read -r -a values
    """, "", 0, (
        r"""
        best=@@0||${values[0]}@@
        for value in "${values[@]}"; do
            if (( value > best )); then best=$value; fi
        done
        printf '%s\n' "$best"
        """,
        r"""
        count=0
        for score in "${values[@]}"; do
            if (( score @@>||>=@@ 60 )); then count=$((count + 1)); fi
        done
        printf '%s\n' "$count"
        """,
        r"""
        n=${values[0]}
        total=0
        for ((i=1; i @@<||<=@@ n; i++)); do
            total=$((total + i))
        done
        printf '%s\n' "$total"
        """,
    )),
    "perl": (r"""
        use strict;
        use warnings;
        my @values = grep { length $_ } split /\s+/, do { local $/; <STDIN> };
    """, "", 0, (
        r"""
        my $best = @@0||$values[0]@@;
        for my $value (@values) {
            $best = $value if $value > $best;
        }
        print "$best\n";
        """,
        r"""
        my $count = grep { $_ @@>||>=@@ 60 } @values;
        print "$count\n";
        """,
        r"""
        my $n = $values[0];
        my $total = 0;
        for my $i (@@1 .. $n - 1||1 .. $n@@) {
            $total += $i;
        }
        print "$total\n";
        """,
    )),
    "r": ('values <- scan(file = "stdin", what = integer(), quiet = TRUE)', "", 0, (
        r"""
        best <- @@0||values[1]@@
        for (value in values) {
            if (value > best) best <- value
        }
        cat(best, "\n", sep = "")
        """,
        r"""
        count <- sum(values @@>||>=@@ 60)
        cat(count, "\n", sep = "")
        """,
        r"""
        n <- values[1]
        total <- sum(@@seq_len(max(0, n - 1))||seq_len(n)@@)
        cat(total, "\n", sep = "")
        """,
    )),
    "kotlin": (r"""
        fun main() {
            val values = System.`in`.bufferedReader().readText().trim()
                .split(Regex("\\s+")).map { it.toLong() }
    """, "}", 4, (
        """
        var best = @@0L||values[0]@@
        for (value in values) {
            if (value > best) best = value
        }
        println(best)
        """,
        """
        val count = values.count { it @@>||>=@@ 60 }
        println(count)
        """,
        """
        val n = values[0]
        val total = (@@1L until n||1L..n@@).sum()
        println(total)
        """,
    )),
    "scala": (r"""
        object Main {
          def main(args: Array[String]): Unit = {
            val values = scala.io.Source.stdin.mkString.trim.split("\\s+").map(_.toInt)
    """, "  }\n}", 4, (
        """
        var best = @@0||values(0)@@
        for (value <- values) {
          if (value > best) best = value
        }
        println(best)
        """,
        """
        val count = values.count(_ @@>||>=@@ 60)
        println(count)
        """,
        """
        val n = values(0)
        val total = (@@1 until n||1 to n@@).sum
        println(total)
        """,
    )),
    "fortran": ("""
        program main
          implicit none
    """, "end program main", 2, (
        """
        integer(kind=8) :: values(3), best
        integer :: i
        read (*,*) values
        best = @@0||values(1)@@
        do i = 1, size(values)
          if (values(i) > best) best = values(i)
        end do
        write (*,'(I0)') best
        """,
        """
        integer :: values(3), total
        read (*,*) values
        total = count(values @@>||>=@@ 60)
        write (*,'(I0)') total
        """,
        """
        integer :: n, i, total
        read (*,*) n
        total = 0
        do i = 1, @@n - 1||n@@
          total = total + i
        end do
        write (*,'(I0)') total
        """,
    )),
    "pascal": ("program Main;", "end.", 0, (
        """
        var
          values: array [1..3] of Int64;
          best: Int64;
          i: Integer;
        begin
          Read(values[1], values[2], values[3]);
          best := @@0||values[1]@@;
          for i := 1 to 3 do
            if values[i] > best then best := values[i];
          WriteLn(best);
        """,
        """
        var
          score, i, count: Integer;
        begin
          count := 0;
          for i := 1 to 3 do
          begin
            Read(score);
            if score @@>||>=@@ 60 then Inc(count);
          end;
          WriteLn(count);
        """,
        """
        var
          n, i, total: Integer;
        begin
          Read(n);
          total := 0;
          for i := 1 to @@n - 1||n@@ do total := total + i;
          WriteLn(total);
        """,
    )),
    "haskell": ("""
        main :: IO ()
        main = do
          values <- map read . words <$> getContents :: IO [Int]
    """, "", 2, (
        """
        let best = foldl max @@0||(head values)@@ values
        print best
        """,
        """
        let count = length (filter (@@>||>=@@ 60) values)
        print count
        """,
        """
        let n = head values
        let total = sum [1 .. @@n - 1||n@@]
        print total
        """,
    )),
    "tcl": (r"set values [regexp -all -inline {\S+} [read stdin]]", "", 0, (
        """
        set best @@0||[lindex $values 0]@@
        foreach value $values {
            if {$value > $best} { set best $value }
        }
        puts $best
        """,
        """
        set count 0
        foreach score $values {
            if {$score @@>||>=@@ 60} { incr count }
        }
        puts $count
        """,
        """
        set n [lindex $values 0]
        set total 0
        for {set i 1} {$i @@<||<=@@ $n} {incr i} {
            incr total $i
        }
        puts $total
        """,
    )),
    "awk": ("{", "}", 4, (
        """
        best = @@0||$1 + 0@@
        for (i = 1; i <= NF; i++) {
            if ($i + 0 > best) best = $i + 0
        }
        print best
        """,
        """
        count = 0
        for (i = 1; i <= NF; i++) {
            if ($i + 0 @@>||>=@@ 60) count++
        }
        print count
        """,
        """
        n = $1
        total = 0
        for (i = 1; i @@<||<=@@ n; i++) total += i
        print total
        """,
    )),
}

LESSONS = {
    "maximum": ("初始值选择", "初始最大值漏掉了全负数",
                "初始最大值为 0 时，任何负数都无法替换它。可以用第一个输入值初始化。"),
    "passing": ("临界值判断", "刚好 60 分也应该计入",
                "题目把 60 分计为及格，比较条件需要覆盖等于 60 的情况。"),
    "summation": ("循环边界", "漏加了最后一个数",
                  "题目包含 N。调整求和范围，让循环取到最后一个数。"),
}

ORIGINAL_DEMOS = {
    "python": "values = list(map(int, input().split()))\nprint(max(values))\n",
    "c": """#include <stdio.h>

int main(void) {
    long long a, b, c;
    if (scanf("%lld %lld %lld", &a, &b, &c) != 3) return 1;
    long long best = a > b ? a : b;
    printf("%lld\\n", best > c ? best : c);
    return 0;
}
""",
    "cpp": """#include <algorithm>
#include <iostream>

int main() {
    long long a, b, c;
    if (!(std::cin >> a >> b >> c)) return 1;
    std::cout << std::max({a, b, c}) << '\\n';
    return 0;
}
""",
    "java": """import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner in = new Scanner(System.in);
        long a = in.nextLong(), b = in.nextLong(), c = in.nextLong();
        System.out.println(Math.max(a, Math.max(b, c)));
    }
}
""",
    "javascript": r"""const values = require("fs").readFileSync(0, "utf8").trim().split(/\s+/).map(Number);
console.log(Math.max(...values));
""",
}


def _template(language, course):
    prefix, suffix, indentation, tasks = PROGRAMS[language]
    body = indent(dedent(tasks[BASICS.index(course)]).strip("\n"), " " * indentation)
    return "\n".join(part for part in (dedent(prefix).strip("\n"), body, suffix) if part) + "\n"


def extended_starter(language, course):
    return CHANGE.sub(lambda item: item[1], _template(language, course))


def extended_repair(code, language, course):
    """Replace a recognized exercise line once while preserving other edits."""
    if language not in PROGRAMS or course not in BASICS:
        return None
    template = _template(language, course)
    marker = CHANGE.search(template)
    start = template.rfind("\n", 0, marker.start()) + 1
    end = template.index("\n", marker.end())
    prefix = template[start:marker.start()]
    suffix = template[marker.end():end]
    expected_line = (prefix + marker[1] + suffix).strip()
    occurrences = list(re.finditer(r"(?m)^([ \t]*)" + re.escape(expected_line) + r"[ \t]*$", code))
    if len(occurrences) != 1:
        return None
    occurrence = occurrences[0]
    first = occurrence.end(1) + len(prefix.lstrip())
    last = first + len(marker[1])
    topic, title, detail = LESSONS[course]
    return {
        "key": "course." + course, "topic": topic, "title": title, "detail": detail,
        "line": code.count("\n", 0, first) + 1, "column": first - code.rfind("\n", 0, first),
        "candidate": code[:first] + marker[2] + code[last:], "level": "error", "evidence": "样例与代码",
    }


def language_example(language):
    item = LANGUAGES[language]
    stdin = "-5 -2 -9\n"
    if language == "sql":
        code = """CREATE TABLE scores (value INTEGER);
INSERT INTO scores (value) VALUES (-5), (-2), (-9);
SELECT MAX(value) FROM scores;
"""
        stdin = ""
    elif language in ORIGINAL_DEMOS:
        code = ORIGINAL_DEMOS[language]
    else:
        code = CHANGE.sub(lambda item: item[2], _template(language, "maximum"))
    return {"language": language, "filename": item["file"], "title": "三个数的最大值",
            "code": code, "stdin": stdin, "expected": "-2"}


def language_examples():
    return {language: language_example(language) for language in LANGUAGES}
