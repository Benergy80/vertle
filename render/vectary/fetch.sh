#!/bin/zsh
# fetch.sh <shot> <vectary image url> : download the enhanced picture and lay the true robot back over it
cd "$(dirname "$0")"
curl -s -o enhanced/$1.webp "$2" && python3 -c "
from PIL import Image
Image.open('enhanced/$1.webp').convert('RGB').save('enhanced/$1.jpg',quality=95)" && python3 -I compose.py ../out/$1.png ../out/$1_product.png enhanced/$1.jpg $1 2>&1 | tail -3
