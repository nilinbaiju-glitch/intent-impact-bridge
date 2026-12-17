using System;
using System.Net;
using System.Runtime.InteropServices;

namespace IntentImpactBridge.Core
{
    /// <summary>Finds the process listening on a local TCP port, using the Windows IP helper API.</summary>
    internal static class PortOwner
    {
        const int AfInet = 2;
        const int TcpTableOwnerPidListener = 3;

        [StructLayout(LayoutKind.Sequential)]
        struct TcpRow
        {
            public uint State, LocalAddr, LocalPort, RemoteAddr, RemotePort, OwningPid;
        }

        [DllImport("iphlpapi.dll", SetLastError = true)]
        static extern uint GetExtendedTcpTable(IntPtr table, ref int size, bool sort, int ipVersion, int tableClass, uint reserved);

        /// <summary>Process id listening on the port, or 0 if none or unknown.</summary>
        public static int Find(int port)
        {
            int size = 0;
            GetExtendedTcpTable(IntPtr.Zero, ref size, false, AfInet, TcpTableOwnerPidListener, 0);
            if (size <= 0 || size > 16 * 1024 * 1024) return 0;
            IntPtr buffer = Marshal.AllocHGlobal(size);
            try
            {
                if (GetExtendedTcpTable(buffer, ref size, false, AfInet, TcpTableOwnerPidListener, 0) != 0) return 0;
                int count = Marshal.ReadInt32(buffer);
                int rowSize = Marshal.SizeOf(typeof(TcpRow));
                for (int i = 0; i < count; i++)
                {
                    var row = (TcpRow)Marshal.PtrToStructure(buffer + 4 + i * rowSize, typeof(TcpRow));
                    int rowPort = (ushort)IPAddress.NetworkToHostOrder((short)row.LocalPort);
                    if (rowPort == port) return (int)row.OwningPid;
                }
                return 0;
            }
            catch (Exception) { return 0; }
            finally
            {
                Marshal.FreeHGlobal(buffer);
            }
        }
    }
}
