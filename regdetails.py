import argparse
import json
import socket
import sys
import textwrap

def write_details(details):
    print('-------------')
    print('Class Details')
    print('-------------')
    print('Class Id: ' + str(details['classid']))
    print(('Days: ' + details['days']).strip())
    print(('Start time: ' + details['starttime']).strip())
    print(('End time: ' + details['endtime']).strip())
    print(('Building: ' + details['bldg']).strip())
    print(('Room: ' + str(details['roomnum'])).strip())

    print('--------------')
    print('Course Details')
    print('--------------')

    print('Course Id: ' + str(details['courseid']))

    dep_nums = []
    for detail in details['deptcoursenums']:
        dep_nums.append(detail['dept'] + ' ' + detail['coursenum'])
    dep_nums.sort()

    for dep_num in dep_nums:
        print('Dept and Number: ' + dep_num)
    print(('Area: ' + details['area']).strip())
    print(textwrap.fill("Title: " + details['title'],
                        width=72, subsequent_indent='   '))
    print(textwrap.fill("Description: " + details['descrip'],
                        width=72, subsequent_indent='   '))
    print(textwrap.fill('Prerequisites: ' + details['prereqs'],
                            width=72, subsequent_indent='   '))

    for prof in sorted(details.get('profnames', [])):
        print ('Professor: ' + prof)

def main():
    parser = argparse.ArgumentParser(description=
        "Registrar application: show details about a class")

    parser.add_argument("host",
        help ="the computer on which the server is running")
    parser.add_argument("port", type=int,
        help ="the port at which the server is listening")
    parser.add_argument("classid", type=int,
        help="the id of the class whose details should be shown")

    args = parser.parse_args()
    host, port, classid = args.host, args.port, args.classid

    try:
        with socket.socket() as sock:
            sock.connect((host, port))

            with sock.makefile(mode='w', encoding='utf-8') as out_flo:
                out_str = json.dumps(['get_details', classid]) + '\n'
                out_flo.write(out_str)
                out_flo.flush()

            with sock.makefile(mode='r', encoding='utf-8') as in_flo:
                in_str = in_flo.readline()

        success, info = json.loads(in_str.rstrip())
        if success:
            write_details(info)
        else:
            print(f"{sys.argv[0]}: {info}", file=sys.stderr)
            sys.exit(1)

    except Exception as ex:
        print(f"{sys.argv[0]}: {ex}", file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()
