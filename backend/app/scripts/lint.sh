#!/usr/bin/env bash
set -ex

ruff check app
ruff format --check app
