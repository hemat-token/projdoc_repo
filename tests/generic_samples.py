"""Sampel kode kecil per bahasa untuk uji analyzer berbasis aturan (generic.py)."""

SAMPLES = {
"objc/Foo.m": '''// Kelas contoh Objective-C.
#import <Foundation/Foundation.h>

@interface Foo : NSObject
- (void)bar;
@end

@implementation Foo
- (void)bar:(int)x {
  NSLog(@"hi");
}
@end

int main(int argc, char **argv) {
  return 0;
}
''',
"ps/deploy.ps1": '''<# Skrip deploy PowerShell. #>
Import-Module Az.Accounts

# Jalankan deploy.
function Invoke-Deploy {
  param($Name)
  Write-Host "go"
}

class Server {
  [string]$Name
}
''',
"groovy/Build.groovy": '''// Skrip build Groovy.
package demo

import groovy.json.JsonSlurper

class Builder {
  private String name = 'x'

  def build(String target) {
    println target
  }

  private void clean() {
  }
}
''',
"perl/App.pm": '''# Modul Perl contoh.
package My::App;
use strict;
use JSON::PP;

# Muat konfigurasi.
sub load_config {
  my ($self) = @_;
  return 1;
}

sub _private_helper { 1 }

get '/health' => sub { 'ok' };
''',
"r/analysis.R": '''# Analisis data R.
library(dplyr)

# Hitung rata-rata.
mean_by <- function(df, col) {
  mean(df[[col]])
}

.hidden <- function() NULL
''',
"web/style.css": '''/* Gaya utama. */
:root {
  --main: #333;
}
@media (max-width: 600px) {
  .card {
    color: red;
  }
}
.header, .footer {
  margin: 0;
}
''',
"web/theme.scss": '''// Tema SCSS.
$primary: #00f;
@mixin rounded($r) {
  border-radius: $r;
}
.btn {
  &:hover { color: red; }
}
''',
"ex/lib/app.ex": '''# Modul Elixir contoh.
defmodule MyApp.Router do
  use Phoenix.Router

  # Daftar pengguna.
  def index(conn, _params) do
    conn
  end

  defp helper(x), do: x

  get "/users", UserController, :index
end
''',
"hs/Main.hs": '''-- | Program Haskell contoh.
module Main where

import qualified Data.Map as M

data User = User { name :: String }

-- | Titik masuk.
main :: IO ()
main = putStrLn "hi"

greet :: String -> String
greet n = "hi " ++ n
''',
"clj/core.clj": ''';; Namespace Clojure contoh.
(ns demo.core
  (:require [clojure.string :as str]))

(defn greet
  "Sapa orang."
  [name]
  (str "hi " name))

(defn- helper [x] x)

(defrecord User [id name])

(defn -main [& args]
  (println "x"))
''',
"fs/Program.fs": '''// Program F# contoh.
module Demo.Program

open System

type User = { Name: string }

let greet (name: string) =
    sprintf "hi %s" name

let private secret = 1

[<EntryPoint>]
let main argv =
    0
''',
"jl/mod.jl": '''# Modul Julia contoh.
module Demo
using LinearAlgebra

struct Point
    x::Float64
end

# Jumlahkan.
function add(a, b)
    a + b
end

square(x) = x * x
const PI2 = 6.28
end
''',
"zig/main.zig": '''// Program Zig contoh.
const std = @import("std");

pub const Point = struct {
    x: i32,
};

pub fn add(a: i32, b: i32) i32 {
    return a + b;
}

fn helper() void {}

pub fn main() void {}

test "add works" {}
''',
"sol/Token.sol": '''// Kontrak token contoh.
pragma solidity ^0.8.0;
import "./Base.sol";

contract Token is Base {
    event Transfer(address from, address to);
    function transfer(address to) public returns (bool) {
        return true;
    }
    function _burn() internal {}
}
''',
"infra/main.tf": '''# Infrastruktur contoh.
variable "region" {
  default = "us-east-1"
}

resource "aws_s3_bucket" "logs" {
  bucket = "my-logs"
}

module "vpc" {
  source = "terraform-aws-modules/vpc/aws"
}
''',
"vb/Calc.vb": ''''Kalkulator VB.NET.
Imports System

Namespace Demo
    Public Class Calc
        Public Function Add(a As Integer, b As Integer) As Integer
            Return a + b
        End Function
        Private Sub Log()
        End Sub
    End Class
End Namespace
''',
"pas/Main.pas": '''// Unit Pascal contoh.
unit MainUnit;

interface
uses SysUtils, Classes;

type
  TCalc = class
    function Add(a, b: Integer): Integer;
  end;

implementation

function TCalc.Add(a, b: Integer): Integer;
begin
  Result := a + b;
end;

end.
''',
"f90/solver.f90": '''! Solver Fortran contoh.
module solver
  implicit none
contains
  subroutine solve(a, b)
    real :: a, b
  end subroutine solve

  function norm(x) result(r)
    real :: x, r
  end function norm
end module solver
''',
"mat/compute.m": '''% Hitung statistik MATLAB.
function y = compute(x)
  y = x * 2;
end

function helper()
end
''',
"erl/srv.erl": '''%% Server Erlang contoh.
-module(srv).
-export([start/0]).

start() ->
    ok.

helper(X) ->
    X.
''',
"nim/app.nim": '''# Aplikasi Nim contoh.
import strutils

type
  User* = object
    name*: string

proc greet*(n: string): string =
  "hi " & n

proc secret() =
  discard
''',
"gql/schema.graphql": '''# Skema GraphQL contoh.
type Query {
  user(id: ID!): User
  users: [User!]!
}

type User {
  id: ID!
  name: String
}

enum Role { ADMIN USER }
''',
}

EXPECT = {
"objc/Foo.m": dict(lang="objc", names=["Foo", "bar", "main"]),
"ps/deploy.ps1": dict(lang="powershell", names=["Invoke-Deploy", "Server"]),
"groovy/Build.groovy": dict(lang="groovy", names=["Builder", "build"], package="demo"),
"perl/App.pm": dict(lang="perl", names=["My::App", "load_config"], routes=[("GET", "/health")]),
"r/analysis.R": dict(lang="r", names=["mean_by"]),
"web/style.css": dict(lang="css", names=[".card", ".header, .footer", "--main"]),
"web/theme.scss": dict(lang="scss", names=["rounded", "$primary", ".btn"]),
"ex/lib/app.ex": dict(lang="elixir", names=["MyApp.Router", "index", "helper"], routes=[("GET", "/users")]),
"hs/Main.hs": dict(lang="haskell", names=["Main", "User", "main", "greet"]),
"clj/core.clj": dict(lang="clojure", names=["greet", "helper", "User", "-main"], package="demo.core"),
"fs/Program.fs": dict(lang="fsharp", names=["Demo.Program", "User", "greet", "main"]),
"jl/mod.jl": dict(lang="julia", names=["Demo", "Point", "add", "square", "PI2"]),
"zig/main.zig": dict(lang="zig", names=["Point", "add", "main", "add works"]),
"sol/Token.sol": dict(lang="solidity", names=["Token", "Transfer", "transfer"]),
"infra/main.tf": dict(lang="hcl", names=["region", "aws_s3_bucket.logs", "vpc"]),
"vb/Calc.vb": dict(lang="vb", names=["Calc", "Add", "Log"], package="Demo"),
"pas/Main.pas": dict(lang="pascal", names=["TCalc", "Add"], package="MainUnit"),
"f90/solver.f90": dict(lang="fortran", names=["solver", "solve", "norm"]),
"mat/compute.m": dict(lang="matlab", names=["compute", "helper"]),
"erl/srv.erl": dict(lang="erlang", names=["srv", "start", "helper"], package="srv"),
"nim/app.nim": dict(lang="nim", names=["User", "greet", "secret"]),
"gql/schema.graphql": dict(lang="graphql", names=["Query", "User", "Role", "users"],
                           routes=[("QUERY", "/graphql#user"), ("QUERY", "/graphql#users")]),
}
