#!/bin/bash

ROOT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null && pwd )"
ENVIRONMENT=testing

while getopts ":e" opt; do
  case $opt in
    e)
        ENVIRONMENT=$OPTARG
      ;;
  esac
done

cd $ROOT_DIR

if [ ! -d "$ROOT_DIR/env/" ]; then
    python3 -m venv env
fi

source env/bin/activate
echo "Installing dependencies...."
pip install -r requirements.txt
echo "Done."

echo "=============================="
echo "Start deployment"
python fabfile.py $1 $2 $3
