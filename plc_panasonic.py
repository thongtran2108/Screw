import clr
clr.AddReference(r'C:\\setup\\m_plc_panasonic.dll')
from m_plc_panasonic import panasonic
data = panasonic()


# write = data.write_data('COM3',115200,'D4090',21)
# read = data.read_data('COM3',115200,'D4090')
# print(read)

def read_data_panasonic(COM,baurade,slot):
    try:
        read = data.read_data(COM,baurade,slot)
        return read
    except:
        ''
def write_data_panasonic(COM,baurade,slot,value):
    write = data.write_data(COM,baurade,slot,value)

# read = read_data_panasonic('COM6',9600,'D6000')
# write_data_panasonic('COM6',9600,'D17823',1)
# while 1:
#     read1 = read_data_panasonic('COM6',9600,'D17823')
#     # print(read)
#     print(read1)
# write_data_panasonic('COM4',9600,'D17820',1)
# write_data_panasonic('COM4',9600,'D17891',0)
