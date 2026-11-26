"use strict";
const offlineDraw=draw;
draw=function(state){
 const recorded=state.summary.source_mode==="RECORDED_SERIAL_CAPTURE";
 $("recorded-records").hidden=!recorded;$("recorded-finish").hidden=!recorded;$("mock-start").hidden=recorded;
 $("receiver-title").textContent=recorded?"RECORDED RECEIVER SERIAL CAPTURE — OFFLINE REPLAY":"LIVE RECEIVER — SHADOW ONLY";
 $("receiver-note").textContent=recorded?"REAL CAPTURED TELEMETRY, NOT A CURRENT LIVE CONNECTION":"Stage A software test. Hardware access is disabled. Mock input never establishes physical reception, PDR or reliability.";
 if(recorded){drawRecorded(state);return;}
 const live=state.summary.source_mode==="LIVE_RECEIVER";
 document.body.classList.toggle("receiver-mode",live);$("receiver-panel").hidden=!live;
 $("speed").querySelector('option[value="1"]').textContent=live?"1× · 1 record/s":"1× · 3 min mock";
 if(!live){offlineDraw(state);return;}
 const s=state.summary,r=state.receiver,rx=state.last_received,e=state.last_event;
 $("provenance").textContent="LIVE RECEIVER — SHADOW ONLY · "+s.evidence_label;
 $("provenance").className="provenance historical";$("mode").value="LIVE_RECEIVER";$("speed").value=state.speed;
 $("status").textContent=state.playback_status;$("progress").textContent=`${s.consumed_events} consumed transport records · ${s.received} accepted RX notifications`;
 $("regime").textContent="MOCK FIXTURE ONLY · NO HARDWARE APPROVAL";
 const detail=(k,v)=>`<div class="receiver-detail"><strong>${esc(k)}</strong><span>${esc(v??"UNKNOWN")}</span></div>`;
 $("receiver-details").innerHTML=detail("MODE / INPUT",s.source_mode+" / "+(s.source_origin??"NONE"))+detail("CONNECTION",r.connection)+detail("APPROVAL",r.approval)+detail("SELECTED SERIAL PORT",r.port??"NOT SELECTED — HARDWARE DISABLED")+detail("TELEMETRY",r.telemetry_status)+detail("FORMAT",r.format)+detail("REPORTED RECEIVER BOOT",r.boot_id)+detail("HOST SESSION",r.host_session_id+" · segment "+r.segment)+detail("LAST EVENT",e?e.source_record.kind+" at fixture t="+e.logical_time_s+" s":"NONE")+detail("LAST ERROR",r.last_error??"NONE")+detail("DEVICE / ROLE",(r.device_id??"UNKNOWN")+" / "+(r.role??"UNKNOWN"))+detail("TIMING",r.clock+" · "+r.elapsed_s+" s");
 $("metric-label").textContent=s.evidence_label+" · Counts describe accepted serial RX notifications, not independently verified over-air packets.";
 $("window-status").textContent="RX ONLY · NO ATTEMPT WINDOWS";
 $("metrics").innerHTML=metric("RECEIVED NOTIFICATIONS",s.received,"Mock fixture · exact duplicate notifications excluded")+metric("VERIFIED PDR","UNKNOWN","No trustworthy TX attempt denominator")+metric("TX ATTEMPTS / RF LOSSES","UNKNOWN","Serial silence never counts as RF loss")+metric("LAST PACKET ID","UNKNOWN","Diagnostic firmware does not emit one")+metric("MEAN RX RSSI",number(s.mean_rssi_dbm," dBm"),"Accepted mock RX only · whole host session")+metric("MEAN RX SNR",number(s.mean_snr_db," dB"),"Accepted mock RX only · whole host session")+metric("LAST RX INTERVAL",number(r.last_reception_interval_s," s"),"Receiver uptime difference · same boot/config/connection")+metric("DUPLICATES / REJECTED",s.duplicates+" / "+s.rejected_lines,"Logged separately; excluded from reception count");
 $("observed").textContent=state.observed_configuration==null?"Unknown / awaiting telemetry":"Mock receiver catalog #"+state.observed_configuration;
 $("tuple").textContent=state.observed_configuration==null?"Configuration UNKNOWN":tuple(state.observed_tuple)+" · Last reported receiver-local setting; remote TX power UNKNOWN";
 $("last-rx").textContent=rx?`Last mock RX: packet ID UNKNOWN · fixture t=${rx.logical_time_s} s · receiver uptime ${rx.source_record.receiver_uptime_us} µs · boot ${rx.boot_id}`:"Last received notification: NONE";
 $("policies").innerHTML=state.recommendations.map(p=>`<article class="policy"><h3>${esc(p.policy)}</h3><div class="recommendation">${p.recommended_configuration==null?"INSUFFICIENT EVIDENCE":"Catalog #"+p.recommended_configuration}</div><div class="tuple">${esc(tuple(p.configuration))}</div><p class="reason">${esc(p.reason)}</p><p class="support">${esc(p.support)}</p><div class="comparison">NEVER APPLIED · NO RADIO COMMAND</div></article>`).join("");
 $("event-log").innerHTML=state.events.map(x=>`<tr><td>${x.log_index}</td><td>${esc(x.kind)}</td><td>${esc(x.data.raw??x.data.reason??JSON.stringify(x.data))}</td><td>${esc(x.evidence_label)}</td></tr>`).join("");
 document.querySelectorAll("button[data-command]").forEach(b=>{const c=b.dataset.command;b.disabled=["start","window"].includes(c)||(c==="pause"&&state.playback_status!=="RUNNING")||(c==="resume"&&state.playback_status!=="PAUSED")||(c==="step"&&(!s.source_origin||s.ended))||(c==="export"&&!s.source_origin);});
 $("export").hidden=!state.last_export;if(state.last_export)$("export").textContent="Mock evidence saved: "+state.last_export.path;
};
$("mock-start").addEventListener("click",()=>request("mock"));
$("recorded-finish").addEventListener("click",()=>request("finish"));

function reportedTuple(c){return c?`SF${c.sf} · ${c.bandwidth_khz} kHz · CR4/${c.coding_rate_denominator} · ${c.tx_power_dbm} dBm`:"UNKNOWN";}
function gpsText(g){return g?(g.fix?`FIX · ${g.latitude}, ${g.longitude}`:"NO FIX · coordinates unavailable")+` · satellites ${g.satellites}`:"UNKNOWN";}
function drawRecorded(state){
 const number=(value,suffix="")=>value==null?"UNKNOWN":Number(value).toFixed(2)+suffix;
 const s=state.summary,r=state.receiver,p=state.capture_provenance,rx=state.last_received;
 document.body.classList.add("receiver-mode");$("receiver-panel").hidden=false;
 $("provenance").textContent=s.evidence_label+" · REAL CAPTURED TELEMETRY, NOT A CURRENT LIVE CONNECTION";
 $("provenance").className="provenance historical";$("mode").value=s.source_mode;$("speed").value=state.speed;
 $("speed").querySelector('option[value="1"]').textContent="1× · 4 saved reads/s";
 $("status").textContent=s.ended?"SAVED CAPTURE REPLAY COMPLETE":state.playback_status==="RUNNING"?"REPLAYING SAVED CAPTURE":state.playback_status+" · SAVED CAPTURE";
 $("progress").textContent=`${s.received} accepted records · ${s.accepted_legacy_data} complete DATA records · ${s.consumed_events} playback records`;
 $("regime").textContent="OFFLINE · NO RADIO CONTROL";
 const detail=(k,v)=>`<div class="receiver-detail"><strong>${esc(k)}</strong><span>${esc(v??"UNKNOWN")}</span></div>`;
 $("receiver-details").innerHTML=detail("CURRENT SERIAL CONNECTION","DISCONNECTED")+detail("ORIGINAL CAPTURE",p.capture_date+" · receiver "+p.captured_port+" · "+p.baudrate+" baud")+detail("HOST SESSION",r.host_session_id)+detail("SOURCE SHA-256",p.capture_sha256)+detail("PLAYBACK",r.playback+" · speed affects presentation only")+detail("TELEMETRY",r.telemetry_status)+detail("GPS",gpsText(state.gps))+detail("RECEIVER PHY VERIFICATION","NOT AVAILABLE")+detail("NEXT HARDWARE TEST","Separate explicit authorization required");
 $("metric-label").textContent="Actual receiver-reported serial fields captured earlier; no simulated outcomes. Accepted notifications alone do not establish a TX attempt ledger.";
 $("window-status").textContent="NO VERIFIED ATTEMPT WINDOWS";
 $("metrics").innerHTML=metric("COMPLETE DATA RECORDS",s.accepted_legacy_data,"Complete, boundary-validated legacy lines only")+metric("PACKET ID RANGE",s.packet_id_min==null?"UNKNOWN":s.packet_id_min+"–"+s.packet_id_max,"Consecutive captured IDs do not establish 100% PDR")+metric("VERIFIED PDR","UNKNOWN","No verified transmitter attempt denominator")+metric("TX ATTEMPTS / RF LOSSES","UNKNOWN","Parser rejects and timeouts are not RF losses")+metric("MEAN RX RSSI",number(s.mean_rssi_dbm," dBm"),"Range "+number(s.rssi_min)+" to "+number(s.rssi_max)+" dBm")+metric("MEAN RX SNR",number(s.mean_snr_db," dB"),"Range "+number(s.snr_min)+" to "+number(s.snr_max)+" dB")+metric("IGNORED / REJECTED",s.ignored_lines+" / "+s.rejected_lines,"Reasons and exact input retained in export")+metric("INDEPENDENT PHY CHECK","NOT AVAILABLE","Payload-reported settings are not register readback");
 $("observed").textContent="Verified receiver PHY: UNKNOWN";
 $("tuple").textContent="Payload-reported transmitter settings: "+reportedTuple(state.payload_reported_tx)+" · not independently verified";
 $("last-rx").textContent=rx?`Last DATA #${rx.packet_id} · HOST RECEIPT ${rx.timestamp??"UNKNOWN"} · not an RF transmission time`:"No complete record consumed yet";
 $("policies").innerHTML=state.recommendations.map(p=>`<article class="policy"><h3>${esc(p.policy)}</h3><div class="recommendation">${p.recommended_configuration==null?"INSUFFICIENT EVIDENCE":"Catalog #"+p.recommended_configuration}</div><div class="tuple">${esc(tuple(p.configuration))}</div><p class="reason">${esc(p.reason)}</p><p class="support">${esc(p.support)}</p><div class="comparison">NEVER APPLIED · NO RADIO COMMAND</div></article>`).join("");
 $("recorded-rows").innerHTML=state.accepted_records.filter(e=>e.source_record.kind==="DATA").map(e=>`<tr><td>${e.packet_id}</td><td>${number(e.rssi_dbm)}</td><td>${number(e.snr_db)}</td><td>${esc(gpsText(e.source_record.gps))}</td><td>${esc(reportedTuple(e.source_record.payload_reported_tx))}</td><td>${esc(e.timestamp??"UNKNOWN")}</td></tr>`).join("");
 $("event-log").innerHTML=state.events.map(e=>`<tr><td>${e.log_index}</td><td>${esc(e.kind)}</td><td>${esc(e.data.raw??e.data.reason??JSON.stringify(e.data))}</td><td>${esc(e.evidence_label)}</td></tr>`).join("");
 document.querySelectorAll("button[data-command]").forEach(b=>{const c=b.dataset.command;b.disabled=c==="window"||(c==="start"&&state.playback_status!=="READY")||(c==="pause"&&state.playback_status!=="RUNNING")||(c==="resume"&&state.playback_status!=="PAUSED")||(c==="step"&&s.ended);});
 $("recorded-finish").disabled=s.ended;$("export").hidden=!state.last_export;
 if(state.last_export)$("export").textContent=(state.last_export.partial?"Partial":"Complete")+" corrected-parser evidence saved: "+state.last_export.path;
}
