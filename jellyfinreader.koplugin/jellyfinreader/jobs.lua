--[[
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/11/30 08:14:55.053213
+ Revised: 	2026/12/04 10:06:35.208342
]]

--[[--
Jellyfin reader jobs: the network work done in a background subprocess: send queued progress,
download one item, or download the items after one so they're there offline.
No KOReader modules: the API client and the file functions are passed in, so it's unit-tested.
Usage: local Jobs = dofile(".../jobs.lua")(core)
  Jobs.run(client, jobs, env) returns a list of results; env = { exists(path), makeDir(dir),
  openFile(path), sinkFor(file) }.
Items from the API use Jellyfin's field names (Id, Name, Series, Format).
Jobs: { kind = "progress", id, percent, finished }
      { kind = "item", item = <item from the API>, prev = <id of the item before it or nil> }
      { kind = "ahead", from = <id>, count = n, known = { [id] = path } }
      { kind = "file", item, path }, { kind = "position", id }
Results: { kind = "progress", id, sent = { percent, finished } }, { kind = "item", entry = {...} },
         { kind = "file", id, path }, { kind = "position", id, percent, played },
         { kind = "error", what = <name>, message = <text> },
         { kind = "gone", what = <name>, id } (Jellyfin no longer has item id: logged, not shown)
--]]--

return function(M)
    local Jobs = {}

    local function entryFor(item, path, prev)
        return { id = item.Id, path = path, name = item.Name, series = item.Series, prev = prev }
    end

    -- Downloads item unless its file is already there (e.g. fetched earlier by another add-on).
    local function fetch(client, item, prev, env)
        local path = M.itemPath(item)
        if not env.exists(path) then
            env.makeDir(M.itemDir(item.Series))
            local ok, err = client.download(item.Id, path, env.openFile, env.sinkFor)
            if not ok then return { kind = "error", what = item.Name, message = err } end
        end
        return { kind = "item", entry = entryFor(item, path, prev) }
    end

    -- Downloads job.item to job.path, whatever is there: a book streamed (read, then deleted).
    local function fetchFile(client, job, env)
        env.makeDir(job.path:match("^(.*)/"))
        local ok, err = client.download(job.item.Id, job.path, env.openFile, env.sinkFor)
        if not ok then return { kind = "error", what = job.item.Name, message = err } end
        return { kind = "file", id = job.item.Id, path = job.path }
    end

    -- A 404 means the item is gone from Jellyfin (deleted, or re-imported under a new id). Asking
    -- again can never succeed and the reader can't fix it, so it's a "gone" result: logged, not shown.
    local GONE = "server answered 404"

    local function failure(what, id, err)
        if err == GONE then return { kind = "gone", what = what, id = id } end
        return { kind = "error", what = what, message = err }
    end

    -- Where Jellyfin says the reader is in an item (another device may have moved it).
    local function position(client, job)
        local item, err = client.item(job.id)
        if not item then return failure("position", job.id, err or "item not found") end
        return { kind = "position", id = job.id, percent = item.Percent, played = item.Played == true }
    end

    -- Progress for a gone item is dropped from the queue too: it could never be sent.
    local function runProgress(client, job, out)
        local ok, err = client.progress(job.id, job.percent, job.finished)
        if ok == nil and err ~= GONE then return table.insert(out, failure("progress", job.id, err)) end
        local sent = { percent = job.percent, finished = job.finished }
        table.insert(out, { kind = "progress", id = job.id, sent = sent })
        if ok == nil then table.insert(out, failure("progress", job.id, err)) end
    end

    local function runAhead(client, job, env, out)
        local current = job.from
        for _ = 1, job.count do
            local next_item, err = client.next(current)
            if next_item == nil then return table.insert(out, failure("next item", current, err)) end
            if not next_item then return end -- caught up: nothing after current yet
            local known = job.known and job.known[next_item.Id]
            if not (known and env.exists(known)) then
                local result = fetch(client, next_item, current, env)
                table.insert(out, result)
                if result.kind == "error" then return end
            end
            current = next_item.Id
        end
    end

    function Jobs.run(client, jobs, env)
        local out = {}
        for _, job in ipairs(jobs) do
            if job.kind == "progress" then
                runProgress(client, job, out)
            elseif job.kind == "item" then
                table.insert(out, fetch(client, job.item, job.prev, env))
            elseif job.kind == "file" then
                table.insert(out, fetchFile(client, job, env))
            elseif job.kind == "position" then
                table.insert(out, position(client, job))
            elseif job.kind == "ahead" then
                runAhead(client, job, env, out)
            end
        end
        return out
    end

    return Jobs
end
