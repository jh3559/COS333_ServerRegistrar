import argparse
import contextlib
import json
import os
import socket
import sqlite3
import sys
import threading
import time

DATABASE_URL = 'file:reg.sqlite?mode=ro'
try:
    IODELAY = int(os.environ.get('IODELAY', '0'))
except ValueError:
    IODELAY = 0
try:
    CDELAY = int(os.environ.get('CDELAY', '0'))
except ValueError:
    CDELAY = 0
SERVERERR = 'A server error occurred. Please contact the system ' \
'administrator.'



# simulate compute delay
def consume_cpu_time(delay):
    initial_thread_time = time.thread_time()
    while (time.thread_time() - initial_thread_time) < delay:
        pass

def write_to_client(sock, message):
    with sock.makefile(mode='w', encoding='utf-8') as flo:
        flo.write(json.dumps(message))
        flo.write('\n')
        flo.flush()

def esc(s):
    r = s.replace("\\", "\\\\").replace("_", r"\_").replace("%", r"\%")
    return r

class OverviewsThread (threading.Thread):
    def __init__(self, sock, args):
        threading.Thread.__init__(self)
        self._sock = sock
        self._dept = args['dept']
        self._num = args['coursenum']
        self._area = args['area']
        self._title = args['title']

    def run(self):
        time.sleep(IODELAY)
        consume_cpu_time(CDELAY)
        with self._sock:
            try:
                with sqlite3.connect(DATABASE_URL, isolation_level=None,
                    uri=True) as connection:

                    with contextlib.closing(connection.cursor()) as cur:
                        sql_code = '''SELECT classes.classid,
                            crosslistings.dept, crosslistings.coursenum,
                            courses.area, courses.title
                            FROM classes, courses, crosslistings
                            WHERE classes.courseid = courses.courseid
                            AND courses.courseid= crosslistings.courseid
                            '''
                        all_args = []

                        if self._dept:
                            sql_code += " AND LOWER(crosslistings.\
                                dept) LIKE ? ESCAPE '\\'"
                            all_args.append(f"%{esc(self._dept)}%")

                        if self._num:
                            sql_code += " AND LOWER(crosslistings.\
                                coursenum) LIKE ? ESCAPE '\\'"
                            all_args.append(f"%{esc(self._num)}%")

                        if self._area:
                            sql_code += " AND LOWER(courses.area) \
                                LIKE ? ESCAPE '\\'"
                            all_args.append(f"%{esc(self._area)}%")

                        if self._title:
                            sql_code += " AND LOWER(courses.title)\
                                LIKE ? ESCAPE '\\'"
                            all_args.append(f"%{esc(self._title)}%")

                        sql_code += '''ORDER by crosslistings.dept ASC,
                        crosslistings.coursenum ASC, classes.classid ASC
                        '''
                        cur.execute(sql_code, all_args)
                        info = []
                        for row in cur.fetchall():
                            info.append({'classid': row[0],
                                'dept': row[1], 'coursenum': row[2],
                                'area': row[3], 'title': row[4]})
                        write_to_client(self._sock, [True, info])

            except Exception as ex:
                print(f"{sys.argv[0]}: {ex}", file=sys.stderr)
                write_to_client(self._sock, [False, SERVERERR])
        print('Closed socket in child thread\nExiting child thread')

class DetailsThread (threading.Thread):
    def __init__(self, sock, classid):
        threading.Thread.__init__(self)
        self._sock = sock
        self._classid = int(classid)

    def run(self):
        time.sleep(IODELAY)
        consume_cpu_time(CDELAY)
        with self._sock:
            try:
                with sqlite3.connect(DATABASE_URL,
                isolation_level=None, uri=True) as connection:

                    with contextlib.closing(connection.cursor()) \
                    as cursor:
                        #getting classes
                        cursor.execute("SELECT courseid, days, " \
                        "starttime, endtime, \
                        bldg, roomnum FROM classes " \
                        "WHERE classid = ?", [self._classid])

                        row = cursor.fetchone()

                        if row is None: # corner case: classid not found
                            payload = [False, \
                            f"no class with classid {self._classid} " \
                            "exists"]
                            write_to_client(self._sock, payload)
                            return

                        courseid, days, starttime, \
                        endtime, bldg, roomnum = row

                        # load data from crosslistings
                        cursor.execute("SELECT dept, coursenum "\
                        "FROM crosslistings WHERE  \
                        courseid = ?", [courseid])
                        table = cursor.fetchall()

                        dep_nums = []
                        for row in table:
                            dept = row[0].strip()
                            coursenum = row[1].strip()
                            dep_nums.append((dept, coursenum))
                        dep_nums.sort()
                        deptcoursenums = []
                        for dept, coursenum in dep_nums:
                            deptcoursenums.append({"dept": dept, \
                            "coursenum":coursenum})

                        cursor.execute("SELECT area, title, "\
                        "descrip, prereqs FROM \
                        courses WHERE courseid = ?", [courseid])
                        row = cursor.fetchone()
                        if row is None:
                            raise RuntimeError("missing course details")
                        area, title, descrip, prereqs = row

                        cursor.execute("SELECT profid FROM " \
                        "coursesprofs " \
                        "WHERE courseid = ?", [str(courseid)])
                        table = cursor.fetchall()
                        profnames = []
                        for (profid,) in table:
                            cursor.execute("SELECT profname "\
                            "FROM profs WHERE profid" \
                                        "= ?", [profid])

                            name_row = cursor.fetchone()
                            if name_row and name_row[0] is not None:
                                profnames.append(name_row[0].strip())
                        profnames.sort()

                        details = {
                            'classid': self._classid,
                            'days':days.strip() if days else '',
                            'starttime':starttime.strip() \
                            if starttime else '',
                            'endtime':endtime.strip() \
                            if endtime else '',
                            'bldg':bldg.strip()  if bldg else '',
                            'roomnum':('' if roomnum is None \
                            else str(roomnum)),
                            'courseid':courseid,
                            'deptcoursenums':deptcoursenums,
                            'area':area.strip() if area else '',
                            'title':title.strip() if title else '',
                            'descrip':descrip.strip() \
                            if descrip else '',
                            'prereqs':prereqs.strip() \
                            if prereqs else '',
                            'profnames': profnames
                        }
                        payload = [True, details]

            except Exception as ex:
                print(f"{sys.argv[0]}: {ex}", file=sys.stderr)
                payload = [False, SERVERERR]
            write_to_client(self._sock, payload)
        print('Closed socket in child thread\nExiting child thread')

def main():
    parser = argparse.ArgumentParser(description =
                                "Server for the registrar application")
    parser.add_argument("port", type = int,
                    help ="the port at which the server should listen")
    port = parser.parse_args().port
    try:
        server_sock = socket.socket()
        if os.name != 'nt':
            server_sock.setsockopt(
                socket.SOL_SOCKET,
                socket.SO_REUSEADDR, 1
            )

        print('Opened server socket')
        server_sock.bind(('', port))
        print('Bound server socket to port')
        server_sock.listen()
        print('Listening')

        while True:
            try:
                sock, _ = server_sock.accept()
                print('Accepted connection, opened socket')
                with sock.makefile(mode='r', \
                encoding='utf-8') as in_flo:
                    i_str = in_flo.readline()
                prog, args = json.loads(i_str.rstrip())

                if prog == 'get_overviews':
                    handler = OverviewsThread(sock, args)
                elif prog == 'get_details':
                    if not isinstance(args, int):
                        write_to_client(sock, [False, \
                        "classid should be an int"])
                        sock.close()
                        continue
                    handler = DetailsThread(sock, int(args))
                else:
                    write_to_client(sock, [False, "unknown request"])
                    sock.close()
                    continue

                handler.start()
                print('Spawned child thread')
                print('Received request: ' + str([prog, args]))
            except Exception as ex:
                print(f"{sys.argv[0]}: {ex}", file=sys.stderr)

    except Exception as ex:
        print(f"{sys.argv[0]}: {ex}", file=sys.stderr)
        sys.exit(1)

if __name__ == '__main__':
    main()
