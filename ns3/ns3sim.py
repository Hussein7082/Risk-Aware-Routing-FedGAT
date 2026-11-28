"""
Packet-level ns-3 (3.44) simulation of a routed scenario.

Input (JSON on argv[1]) describes one run:
  links : list of [u, v, rate_Mbps, prop_ms]               (directed links)
  bg    : list of [link_idx, mean_Mbps, bursty(0/1)]        background per directed link
  flows : list of [path(list of nodes), rate_Mbps]         routed flows (may be empty)
  sim_time, warmup, seed, n_nodes
Output (JSON on argv[2]):
  per background link: mean/std delay (ms), per flow: delay histogram summary.

Background traffic: one-hop UDP On-Off source per directed link.
  bursty : exp On (10 ms) / Off (20 ms),  duty 1/3,  peak = 3 x mean   (can exceed link rate)
  smooth : exp On (2 ms)  / Off (2 ms),   duty 0.5,  peak = mean/0.5
Main flows: UDP On-Off with exp On/Off (5 ms / 5 ms), peak = 2 x rate, 1000-byte packets,
routed hop-by-hop with static host routes to a per-flow sink stub node.
"""
import json, sys
import numpy as np
from ns import ns

PKT = 1000


def main(spec_path, out_path):
    S = json.load(open(spec_path))
    ns.RngSeedManager.SetSeed(1 + S["seed"])
    ns.RngSeedManager.SetRun(1)
    n = S["n_nodes"]
    links, flows = S["links"], S["flows"]
    nodes = ns.NodeContainer(); nodes.Create(n)
    stubs = ns.NodeContainer(); stubs.Create(max(len(flows), 1))
    inet = ns.InternetStackHelper(); inet.Install(nodes); inet.Install(stubs)
    addr = ns.Ipv4AddressHelper()
    p2p = ns.PointToPointHelper()
    p2p.SetQueue("ns3::DropTailQueue<Packet>", "MaxSize", ns.QueueSizeValue(ns.QueueSize("3000p")))

    # one physical p2p link per undirected pair; per-direction rate set on each device
    pair = {}
    for i, (u, v, r, d) in enumerate(links):
        pair.setdefault(tuple(sorted((u, v))), {})[(u, v)] = (i, r, d)
    nh = {}      # (u,v) -> (if index at u, ip of v on that link)
    subnet = 0
    for (a, b), dirs in pair.items():
        d_ms = list(dirs.values())[0][2]
        p2p.SetChannelAttribute("Delay", ns.StringValue(f"{d_ms:.4f}ms"))
        p2p.SetDeviceAttribute("DataRate", ns.StringValue("10Mbps"))
        dev = p2p.Install(nodes.Get(a), nodes.Get(b))
        for k, (x, y) in enumerate([(a, b), (b, a)]):
            if (x, y) in dirs:
                dev.Get(k).SetAttribute("DataRate", ns.StringValue(f"{dirs[(x, y)][1]}Mbps"))
        addr.SetBase(ns.Ipv4Address(f"10.{subnet // 250}.{subnet % 250}.0"), ns.Ipv4Mask("255.255.255.0"))
        subnet += 1
        ifc = addr.Assign(dev)
        ipa, ipb = ifc.GetAddress(0), ifc.GetAddress(1)
        ia = nodes.Get(a).GetObject[ns.Ipv4]().GetInterfaceForDevice(dev.Get(0))
        ib = nodes.Get(b).GetObject[ns.Ipv4]().GetInterfaceForDevice(dev.Get(1))
        nh[(a, b)] = (ia, ipb)
        nh[(b, a)] = (ib, ipa)

    T0, T1 = S["warmup"], S["warmup"] + S["sim_time"]
    sinkh = ns.PacketSinkHelper("ns3::UdpSocketFactory",
                                ns.InetSocketAddress(ns.Ipv4Address.GetAny(), 9).ConvertTo())
    port_info = {}
    # background
    for li, mean_mbps, bursty in S["bg"]:
        u, v = links[li][0], links[li][1]
        if mean_mbps <= 0:
            continue
        port = 1000 + li
        sk = ns.PacketSinkHelper("ns3::UdpSocketFactory",
                                 ns.InetSocketAddress(ns.Ipv4Address.GetAny(), port).ConvertTo())
        sk.Install(nodes.Get(v)).Start(ns.Seconds(0))
        oo = ns.OnOffHelper("ns3::UdpSocketFactory", ns.InetSocketAddress(nh[(u, v)][1], port).ConvertTo())
        on, off, duty = (0.01, 0.02, 1 / 3) if bursty else (0.002, 0.002, 0.5)
        oo.SetAttribute("OnTime", ns.StringValue(f"ns3::ExponentialRandomVariable[Mean={on}]"))
        oo.SetAttribute("OffTime", ns.StringValue(f"ns3::ExponentialRandomVariable[Mean={off}]"))
        oo.SetAttribute("DataRate", ns.StringValue(f"{mean_mbps / duty:.4f}Mbps"))
        oo.SetAttribute("PacketSize", ns.UintegerValue(PKT))
        app = oo.Install(nodes.Get(u)); app.Start(ns.Seconds(0.01)); app.Stop(ns.Seconds(T1))
        port_info[port] = ("bg", li)

    # routed flows via stub sinks + static host routes
    srh = ns.Ipv4StaticRoutingHelper()
    p2s = ns.PointToPointHelper()
    p2s.SetDeviceAttribute("DataRate", ns.StringValue("10Gbps"))
    p2s.SetChannelAttribute("Delay", ns.StringValue("0ms"))
    for fi, (path, rate) in enumerate(flows):
        dnode = path[-1]
        dev = p2s.Install(nodes.Get(dnode), stubs.Get(fi))
        addr.SetBase(ns.Ipv4Address(f"172.{16 + fi // 250}.{fi % 250}.0"), ns.Ipv4Mask("255.255.255.0"))
        ifc = addr.Assign(dev)
        stub_ip = ifc.GetAddress(1)
        # stub default route back (not needed for UDP but keeps stack consistent)
        for h in range(len(path) - 1):
            u, v = path[h], path[h + 1]
            iface, nxt = nh[(u, v)]
            sr = srh.GetStaticRouting(nodes.Get(u).GetObject[ns.Ipv4]())
            sr.AddHostRouteTo(stub_ip, nxt, iface)
        port = 20000 + fi
        sk = ns.PacketSinkHelper("ns3::UdpSocketFactory",
                                 ns.InetSocketAddress(ns.Ipv4Address.GetAny(), port).ConvertTo())
        sk.Install(stubs.Get(fi)).Start(ns.Seconds(0))
        oo = ns.OnOffHelper("ns3::UdpSocketFactory", ns.InetSocketAddress(stub_ip, port).ConvertTo())
        oo.SetAttribute("OnTime", ns.StringValue("ns3::ExponentialRandomVariable[Mean=0.005]"))
        oo.SetAttribute("OffTime", ns.StringValue("ns3::ExponentialRandomVariable[Mean=0.005]"))
        oo.SetAttribute("DataRate", ns.StringValue(f"{2 * rate:.4f}Mbps"))
        oo.SetAttribute("PacketSize", ns.UintegerValue(PKT))
        app = oo.Install(nodes.Get(path[0])); app.Start(ns.Seconds(0.02)); app.Stop(ns.Seconds(T1))
        port_info[port] = ("flow", fi)

    fmh = ns.FlowMonitorHelper()
    mon = fmh.InstallAll()
    mon.SetAttribute("DelayBinWidth", ns.DoubleValue(0.0005))
    mon.SetAttribute("StartTime", ns.TimeValue(ns.Seconds(T0)))
    ns.Simulator.Stop(ns.Seconds(T1 + 2.0))
    ns.Simulator.Run()
    mon.CheckForLostPackets()
    cls = ns.DynamicCast[ns.Ipv4FlowClassifier](fmh.GetClassifier())
    out = {"bg": {}, "flow": {}}
    for item in mon.GetFlowStats():
        fid, st = item.first, item.second
        t = cls.FindFlow(fid)
        info = port_info.get(int(t.destinationPort))
        if info is None or st.rxPackets == 0:
            continue
        h = st.delayHistogram
        nb = h.GetNBins()
        cnt = np.array([h.GetBinCount(i) for i in range(nb)], dtype=float)
        ctr = (np.arange(nb) + 0.5) * 0.5          # ms bin centres (0.5 ms bins)
        keep = cnt > 0
        rec = dict(rx=int(st.rxPackets), tx=int(st.txPackets), lost=int(st.lostPackets),
                   c=ctr[keep].round(3).tolist(), n=cnt[keep].astype(int).tolist())
        out[info[0]][str(info[1])] = rec
    ns.Simulator.Destroy()
    json.dump(out, open(out_path, "w"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
