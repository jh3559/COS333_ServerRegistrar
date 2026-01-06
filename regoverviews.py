import argparse
import json
import socket
import sys
import textwrap

def table_print(courses):
    # print table in expected format
    print('%5s %4s %6s %4s %s' % ("ClsId", "Dept", "CrsNum", "Area",
                                  "Title"))
    print("----- ---- ------ ---- -----")
    for course in courses:
        print(textwrap.fill("%5s %4s %6s %4s %s" % (course['classid'],
        course['dept'], course['coursenum'], (course['area'] or ""),
        (course['title'] or "")), width=72, subsequent_indent=' ' * 23))

def main():
    # parse arguments
    parser = argparse.ArgumentParser\
    (description = "Registrar application: show overviews of classes")
    parser.add_argument("-d", metavar = "dept",
    help ="show only those classes whose department contains dept")
    parser.add_argument("-n", metavar = "num",
    help ="show only those classes whose course number contains num")
    parser.add_argument("-a", metavar = "area",
    help ="show only those classes whose distrib area contains area")
    parser.add_argument("-t", metavar = "title",
    help ="show only those classes whose course title contains title")
    parser.add_argument("host",
                    help="the computer on which the server is running")
    parser.add_argument("port", type=int,
        help="the port at which the server is listening")
    args = parser.parse_args()

    try:
        host = args.host
        port = args.port
        criteria = {'dept':(args.d or '').lower(),
                    'coursenum':(args.n or '').lower(),
                    'area':(args.a or '').lower(),
                    'title':(args.t or '').lower()}

        with socket.socket() as sock:
            sock.connect((host, port))

            with sock.makefile(mode='w', encoding='utf-8') as out_flo:
                out_str = json.dumps(['get_overviews', criteria]) + '\n'
                out_flo.write(out_str)
                out_flo.flush()

            with sock.makefile(mode='r', encoding='utf-8') as in_flo:
                in_str = in_flo.readline()

        success, info = json.loads(in_str.rstrip())
        if success:
            table_print(info)
        else:
            print(f"{sys.argv[0]}: {info}", file=sys.stderr)
            sys.exit(1)

    except Exception as ex:
        print(f"{sys.argv[0]}: {ex}", file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()
